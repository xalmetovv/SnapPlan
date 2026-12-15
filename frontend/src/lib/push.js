import { api } from "./api"

export const pushSupported = "serviceWorker" in navigator && "PushManager" in window && "Notification" in window

function decodeKey(key) {
  const base64 = (key + "=".repeat((4 - (key.length % 4)) % 4)).replaceAll("-", "+").replaceAll("_", "/")
  return Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))
}

export async function pushSubscription() {
  if (!pushSupported || Notification.permission !== "granted") return null
  const registration = await navigator.serviceWorker.getRegistration()
  return (await registration?.pushManager.getSubscription()) ?? null
}

export async function enablePush() {
  if ((await Notification.requestPermission()) !== "granted") {
    throw new Error("Notifications are blocked for this site. Allow them in your browser's site settings.")
  }
  const registration = await navigator.serviceWorker.ready
  const { key } = await api("/push/key")
  let subscription
  try {
    subscription = await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: decodeKey(key) })
  } catch {
    throw new Error("This browser could not connect to its notification service. Reminders still appear inside SnapPlan.")
  }
  const { endpoint, keys } = subscription.toJSON()
  await api("/push/subscribe", { method: "POST", body: { endpoint, keys } })
  return subscription
}

export async function disablePush() {
  const subscription = await pushSubscription()
  if (!subscription) return
  await api("/push/unsubscribe", { method: "POST", body: { endpoint: subscription.endpoint } })
  await subscription.unsubscribe()
}
