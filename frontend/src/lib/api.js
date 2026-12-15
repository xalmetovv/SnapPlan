import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

function readDetail(detail) {
  if (typeof detail === "string") return detail
  const first = detail?.[0]
  if (!first) return null
  const text = first.msg.replace(/^Value error, /, "")
  const field = first.loc?.at(-1)
  // "String should have at least 8 characters" needs to say which field.
  return first.type === "value_error" ? text : `${String(field).replaceAll("_", " ")}: ${text}`
}

export async function api(path, { method = "GET", body } = {}) {
  const isForm = body instanceof FormData
  let response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body && !isForm ? { "Content-Type": "application/json" } : undefined,
      body: isForm ? body : body && JSON.stringify(body),
    })
  } catch {
    throw new ApiError("Cannot reach SnapPlan. Check your connection and try again.", 0)
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(readDetail(data?.detail) ?? "SnapPlan is not responding. Try again in a moment.", response.status)
  }
  return data
}

export function toQuery(params) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    for (const v of [value].flat()) if (v) query.append(key, v)
  }
  return query.toString()
}

export const useMe = () =>
  useQuery({
    queryKey: ["me"],
    queryFn: () => api("/auth/me").catch((e) => { if (e.status === 401) return null; throw e }),
    staleTime: Infinity,
  })

/** Logs the page in or out. Nothing of the previous account may stay on screen. */
export function setAccount(client, me) {
  client.setQueryData(["me"], me)
  client.removeQueries({ predicate: (query) => query.queryKey[0] !== "me" })
}

export const useItems =(params = {}, options = {}) =>
  useQuery({
    queryKey: ["items", params],
    queryFn: () => api(`/items?${toQuery(params)}`),
    placeholderData: keepPreviousData,
    ...options,
  })

export const isReading = (shot) => shot.status === "queued" || shot.status === "processing"

export const useScreenshots = (params = {}) =>
  useQuery({
    queryKey: ["screenshots", params],
    queryFn: () => api(`/screenshots?${toQuery(params)}`),
    placeholderData: keepPreviousData,
    // Watch closely only while the AI is reading something.
    refetchInterval: (query) => (query.state.data?.some(isReading) ? 1500 : false),
  })

export const useNotifications = () =>
  useQuery({ queryKey: ["notifications"], queryFn: () => api("/notifications"), refetchInterval: 15_000 })

export const useSummary = () => useQuery({ queryKey: ["summary"], queryFn: () => api("/summary") })

/** A mutation that refreshes everything the schedule is shown in. */
export function useAction(fn, options = {}) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: fn,
    ...options,
    onSuccess: async (...args) => {
      client.invalidateQueries({ queryKey: ["items"] })
      client.invalidateQueries({ queryKey: ["screenshots"] })
      client.invalidateQueries({ queryKey: ["item"] })
      client.invalidateQueries({ queryKey: ["notifications"] })
      await options.onSuccess?.(...args)
    },
  })
}
