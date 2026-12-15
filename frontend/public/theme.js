// Runs before the first paint, so a dark-mode user never sees a white flash.
;(function () {
  var dark = matchMedia("(prefers-color-scheme: dark)")
  window.applyTheme = function () {
    var choice = localStorage.getItem("theme") || "system"
    document.documentElement.classList.toggle("dark", choice === "dark" || (choice === "system" && dark.matches))
  }
  dark.addEventListener("change", window.applyTheme)
  window.applyTheme()
})()
