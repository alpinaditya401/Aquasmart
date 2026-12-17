"use client"

import { type ReactNode, useEffect, useRef, useState } from "react"
import { updatePondScene } from "./story-scene"

const CHAPTERS = [
  "Mengenal air",
  "Membaca sinyal",
  "Melihat perubahan",
  "Menentukan langkah",
  "Mulai merawat",
]

export function StoryShell({ children }: { children: ReactNode }) {
  const root = useRef<HTMLDivElement>(null)
  const [active, setActive] = useState(0)

  useEffect(() => {
    const element = root.current
    if (!element || typeof IntersectionObserver === "undefined") return
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) setActive(Number((entry.target as HTMLElement).dataset.chapter))
        }
      },
      { rootMargin: "-35% 0px -60% 0px" },
    )
    for (const chapter of element.querySelectorAll("[data-chapter]")) observer.observe(chapter)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    const element = root.current
    if (!element) return
    const chapter = element.querySelector<HTMLElement>("[data-water-chapter]")
    if (!chapter) return
    let disposed = false
    let revert: (() => void) | undefined
    let fallback: IntersectionObserver | undefined
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)")
    const connection = (
      navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } }
    ).connection

    // No animation dependency is downloaded for reduced motion or data-saving connections.
    if (
      reduced.matches ||
      connection?.saveData ||
      /(^|-)2g$/.test(connection?.effectiveType ?? "")
    ) {
      if (typeof IntersectionObserver === "undefined") return
      fallback = new IntersectionObserver(
        (entries) => {
          for (const entry of entries) {
            if (entry.isIntersecting)
              updatePondScene(chapter, Number((entry.target as HTMLElement).dataset.sceneLevel))
          }
        },
        { rootMargin: "-40% 0px -45% 0px" },
      )
      for (const step of chapter.querySelectorAll("[data-scene-level]")) fallback.observe(step)
      return () => fallback?.disconnect()
    }

    const timer = window.setTimeout(async () => {
      let modules: [typeof import("gsap"), typeof import("gsap/ScrollTrigger")]
      try {
        modules = await Promise.all([import("gsap"), import("gsap/ScrollTrigger")])
      } catch {
        return // The complete story and manual demo remain usable if a motion chunk cannot load.
      }
      const [{ gsap }, { ScrollTrigger }] = modules
      if (disposed) return
      gsap.registerPlugin(ScrollTrigger)
      const context = gsap.context(() => {
        gsap.to("[data-hero-rings]", {
          y: 100,
          opacity: 0.1,
          ease: "none",
          scrollTrigger: {
            trigger: "#cerita-01",
            start: "top top",
            end: "bottom top",
            scrub: true,
          },
        })
        gsap.fromTo(
          "[data-pond-art]",
          { y: 16, scale: 0.97 },
          {
            y: -16,
            scale: 1.025,
            ease: "none",
            scrollTrigger: { trigger: chapter, start: "top 20%", end: "bottom 80%", scrub: 0.35 },
          },
        )
        ScrollTrigger.create({
          trigger: chapter,
          start: "top 20%",
          end: "bottom 80%",
          onUpdate: (self) => updatePondScene(chapter, Math.sin(self.progress * Math.PI) ** 1.6),
          onLeave: () => updatePondScene(chapter, 0),
          onLeaveBack: () => updatePondScene(chapter, 0),
        })
      }, element)
      revert = () => context.revert()
    }, 300)

    return () => {
      disposed = true
      window.clearTimeout(timer)
      fallback?.disconnect()
      revert?.()
    }
  }, [])

  return (
    <div className="water-story" ref={root}>
      {children}
      <nav className="story-chapters" aria-label="Lima bab cerita AquaSmart">
        <span className="story-chapter-caption" aria-hidden="true">
          {CHAPTERS[active]}
        </span>
        <ol>
          {CHAPTERS.map((label, index) => (
            <li key={label}>
              <a
                href={`#cerita-0${index + 1}`}
                aria-current={active === index ? "step" : undefined}
                aria-label={`Bab ${index + 1}: ${label}`}
              >
                <span>{String(index + 1).padStart(2, "0")}</span>
                <span className="story-chapter-tip" aria-hidden="true">
                  {label}
                </span>
              </a>
            </li>
          ))}
        </ol>
      </nav>
    </div>
  )
}
