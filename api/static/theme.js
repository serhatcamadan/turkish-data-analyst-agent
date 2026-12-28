"use strict";
// Light is the default; dark only if the visitor chose it before.
try {
  if (localStorage.getItem("theme") === "dark") document.documentElement.dataset.theme = "dark";
} catch {
  // Storage can be switched off. The page then stays light.
}
