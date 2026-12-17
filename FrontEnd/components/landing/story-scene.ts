export function updatePondScene(chapter: HTMLElement, input: number) {
  const level = Math.min(1, Math.max(0, Number.isFinite(input) ? input : 0))
  const ntu = Math.round(12 + level * 168)
  const state = level > 0.65 ? "Keruh" : level > 0.15 ? "Mulai berubah" : "Jernih"
  chapter.style.setProperty("--water-murk", level.toFixed(3))
  chapter.dataset.waterState = level > 0.65 ? "dark" : "light"
  const number = chapter.querySelector<HTMLOutputElement>("[data-demo-ntu]")
  const label = chapter.querySelector<HTMLElement>("[data-demo-state]")
  const slider = chapter.querySelector<HTMLInputElement>("[data-demo-slider]")
  if (number && number.textContent !== String(ntu)) number.textContent = String(ntu)
  if (label && label.textContent !== state) label.textContent = state
  if (slider) {
    slider.value = String(Math.round(level * 100))
    slider.setAttribute("aria-valuetext", `${ntu} NTU, ${state.toLowerCase()}, ilustrasi`)
  }
}
