"use client"

import Image from "next/image"
import { updatePondScene } from "./story-scene"

export function PondDemo() {
  return (
    <figure className="story-pond" aria-label="Demo ilustrasi kolam yang berubah mengikuti scroll">
      <div className="story-pond-topline">
        <span>
          <i aria-hidden="true" /> Skenario kolam
        </span>
        <span data-demo-state>Jernih</span>
      </div>
      <div className="story-pond-art" data-pond-art>
        <Image
          src="/pond-story.webp"
          alt="Render isometrik tiga kolam bundar dan fasilitas budidaya"
          width={1200}
          height={800}
          unoptimized
          loading="lazy"
          sizes="(max-width: 760px) 100vw, 65vw"
        />
        <svg className="story-water-veil" viewBox="0 0 1536 1024" aria-hidden="true">
          <defs>
            <radialGradient id="story-sediment">
              <stop offset="0" stopColor="#60713a" stopOpacity=".96" />
              <stop offset=".72" stopColor="#4b5a2a" stopOpacity=".9" />
              <stop offset="1" stopColor="#384b24" stopOpacity="0" />
            </radialGradient>
          </defs>
          <ellipse
            cx="735"
            cy="274"
            rx="214"
            ry="108"
            transform="rotate(-3 735 274)"
            fill="url(#story-sediment)"
          />
          <ellipse
            cx="1230"
            cy="440"
            rx="204"
            ry="119"
            transform="rotate(13 1230 440)"
            fill="url(#story-sediment)"
          />
          <ellipse
            cx="795"
            cy="627"
            rx="248"
            ry="156"
            transform="rotate(3 795 627)"
            fill="url(#story-sediment)"
          />
        </svg>
        <span className="story-sensor-point" aria-hidden="true">
          <i />
          Titik pemantauan
        </span>
      </div>
      <div className="story-pond-reading">
        <div>
          <span>Kekeruhan ilustrasi</span>
          <p>
            <output id="demo-ntu" data-demo-ntu aria-live="off">
              12
            </output>
            <span>
              {" "}
              NTU<sup>³</sup>
            </span>
          </p>
        </div>
        <span className="story-pond-index" aria-hidden="true">
          AQS / 01
        </span>
      </div>
      <label className="story-demo-slider" htmlFor="demo-water">
        <span>
          Atau geser untuk mencoba <span aria-hidden="true">↔</span>
        </span>
        <input
          id="demo-water"
          type="range"
          min="0"
          max="100"
          defaultValue="0"
          data-demo-slider
          aria-describedby="demo-caption"
          aria-valuetext="12 NTU, jernih, ilustrasi"
          onInput={(event) => {
            const chapter = event.currentTarget.closest<HTMLElement>("[data-water-chapter]")
            if (chapter) updatePondScene(chapter, Number(event.currentTarget.value) / 100)
          }}
        />
      </label>
      <figcaption id="demo-caption">
        Render isometrik. Warna dan angka adalah ilustrasi, bukan data alat. Scroll melanjutkan
        skenario.<sup>³</sup>
      </figcaption>
    </figure>
  )
}
