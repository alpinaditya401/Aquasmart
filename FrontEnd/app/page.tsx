import type { Metadata } from "next"
import Link from "next/link"
import { PondDemo } from "@/components/landing/pond-demo"
import { StoryShell } from "@/components/landing/story-shell"
import "./story.css"

export const metadata: Metadata = {
  title: "AquaSmart — Air berubah. Kita perlu tahu.",
  description:
    "Kenali cerita di balik air kolam. Jelajahi pH, suhu, dan kekeruhan melalui pengalaman AquaSmart, lalu buka ruang pemantauan budidaya Anda.",
}

function Arrow({ down = false }: { down?: boolean }) {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      aria-hidden="true"
      style={down ? { transform: "rotate(135deg)" } : undefined}
    >
      <path d="M5 19 19 5M5 5h14v14" />
    </svg>
  )
}

function Note({ number }: { number: 1 | 2 | 3 }) {
  return (
    <sup>
      <a href={`#catatan-${number}`} aria-label={`Baca catatan ${number}`}>
        {["¹", "²", "³"][number - 1]}
      </a>
    </sup>
  )
}

// This public story is static and remains available when the sensor backend is asleep.
// Sensor examples never masquerade as live readings; the authenticated dashboard owns those.
export default function Home() {
  return (
    <StoryShell>
      <a className="story-skip" href="#cerita-02">
        Lewati pengantar
      </a>
      <header className="story-header">
        <Link href="/" className="story-brand" aria-label="AquaSmart, beranda">
          AquaSmart<span>.</span>
        </Link>
        <span className="story-header-note">Teknologi untuk kehidupan di air.</span>
        <Link href="/dashboard" prefetch={false} className="story-nav-login">
          Dashboard <Arrow />
        </Link>
      </header>

      <main id="konten" tabIndex={-1}>
        <section
          id="cerita-01"
          className="story-chapter story-hero"
          data-chapter="0"
          aria-labelledby="story-title"
        >
          <div className="story-hero-rings" data-hero-rings aria-hidden="true">
            <svg viewBox="0 0 1300 850" fill="none" aria-hidden="true">
              <g stroke="currentColor" strokeWidth=".7">
                <ellipse cx="780" cy="560" rx="490" ry="235" transform="rotate(-18 780 560)" />
                <ellipse cx="780" cy="560" rx="425" ry="204" transform="rotate(-18 780 560)" />
                <ellipse cx="780" cy="560" rx="360" ry="173" transform="rotate(-18 780 560)" />
                <ellipse cx="780" cy="560" rx="295" ry="142" transform="rotate(-18 780 560)" />
                <ellipse cx="780" cy="560" rx="230" ry="111" transform="rotate(-18 780 560)" />
                <path d="M0 560h1300M780 120v730" strokeDasharray="3 14" opacity=".35" />
              </g>
              <circle cx="1040" cy="360" r="5" fill="currentColor" />
              <circle cx="468" cy="676" r="3" fill="currentColor" />
            </svg>
          </div>
          <div className="story-hero-copy">
            <p className="story-eyebrow">
              <span className="story-live-dot" /> AQUASMART / CERITA TENTANG AIR
            </p>
            <h1 id="story-title">
              Air berubah.
              <br />
              <span>Kita perlu tahu.</span>
            </h1>
            <p className="story-hero-description">
              Di balik permukaan yang tenang, ada kehidupan yang bergantung pada air. Mari belajar
              membaca tandanya.
            </p>
            <div className="story-actions">
              <a className="story-button story-button-light" href="#cerita-02">
                Ikuti ceritanya <Arrow down />
              </a>
              <Link
                className="story-button story-button-outline"
                href="/dashboard"
                prefetch={false}
              >
                Buka dashboard <Arrow />
              </Link>
            </div>
          </div>
          <div className="story-hero-bottom">
            <span>pH / SUHU / KEKERUHAN</span>
            <span>
              Scroll untuk mulai <span aria-hidden="true">↓</span>
            </span>
          </div>
          <span className="story-hero-word" aria-hidden="true">
            AQUA.
          </span>
        </section>

        <section
          id="cerita-02"
          className="story-chapter story-sensors"
          data-chapter="1"
          aria-labelledby="sensors-title"
        >
          <div className="story-section-top">
            <span>02 / MEMBACA SINYAL</span>
            <span>Yang kecil, berarti.</span>
          </div>
          <div className="story-sensors-intro">
            <h2 id="sensors-title">
              Setiap angka
              <br />
              punya cerita.
            </h2>
            <p>
              Bukan sekadar melihat air. Pahami keasamannya, rasakan suhunya, kenali kejernihannya.
              Tiga sudut pandang untuk membaca kondisi kolam.
            </p>
          </div>
          <div
            className="story-metrics"
            role="group"
            aria-label="Contoh ilustrasi parameter air, bukan data sensor langsung"
          >
            <article>
              <h3>Keasaman</h3>
              <p className="story-big-number">
                7,2
                <Note number={1} />
              </p>
              <div className="story-stat-bottom">
                <span>pH</span>
                <p>
                  Keseimbangan yang
                  <br />
                  tak terlihat mata.
                </p>
              </div>
            </article>
            <article>
              <h3>Temperatur</h3>
              <p className="story-big-number">
                28,4
                <Note number={2} />
              </p>
              <div className="story-stat-bottom">
                <span>°C</span>
                <p>
                  Hangatnya air.
                  <br />
                  Nyamannya kehidupan.
                </p>
              </div>
            </article>
            <article>
              <h3>Kekeruhan</h3>
              <p className="story-big-number">
                12
                <Note number={3} />
              </p>
              <div className="story-stat-bottom">
                <span>NTU</span>
                <p>
                  Seberapa jernih
                  <br />
                  cerita di bawah air?
                </p>
              </div>
            </article>
          </div>
          <p className="story-example-note">
            <span aria-hidden="true">↗</span> Angka ilustrasi. Pembacaan alat Anda tersedia di
            dashboard.
          </p>
        </section>

        <section
          id="cerita-03"
          className="story-chapter story-water-chapter"
          data-chapter="2"
          data-water-chapter
          data-water-state="light"
          aria-labelledby="demo-title"
        >
          <div className="story-water-shade" aria-hidden="true" />
          <div className="story-section-top">
            <span>03 / MELIHAT PERUBAHAN</span>
            <span>Satu adegan. Banyak cerita.</span>
          </div>
          <div className="story-demo-grid">
            <div className="story-demo-narrative">
              <article className="story-demo-step" data-scene-level="0">
                <span className="story-eyebrow">01 — SEKILAS TENANG</span>
                <h2 id="demo-title">
                  Air yang sama.
                  <br />
                  Cerita yang
                  <br />
                  berbeda.
                </h2>
                <p>
                  Permukaan bisa tampak tenang. Di bawahnya, kondisi air terus berubah. Geser
                  halaman dan lihat skenario kolam ini.
                </p>
                <span className="story-scroll-line" aria-hidden="true">
                  Lanjutkan scroll ↓
                </span>
              </article>
              <article className="story-demo-step" data-scene-level="1">
                <span className="story-eyebrow">02 — MULAI BERUBAH</span>
                <h3>
                  Ketika jernih
                  <br />
                  menjadi keruh.
                </h3>
                <p>
                  Pada ilustrasi ini, warna air menggelap dan angka kekeruhan meningkat. Perubahan
                  kecil menjadi lebih mudah diperhatikan ketika punya konteks.
                  <Note number={3} />
                </p>
              </article>
              <article className="story-demo-step" data-scene-level="0">
                <span className="story-eyebrow">03 — MEMBACA KEMBALI</span>
                <h3>
                  Amati perubahan.
                  <br />
                  Pahami arahnya.
                </h3>
                <p>
                  Skenario kembali jernih. Pada kolam nyata, pemulihan perlu tindakan dan pengukuran
                  ulang. Data membantu melihat perjalanan itu, bukan menjanjikan hasil instan.
                </p>
              </article>
            </div>
            <div className="story-demo-sticky">
              <PondDemo />
            </div>
          </div>
        </section>

        <section
          id="cerita-04"
          className="story-chapter story-decisions"
          data-chapter="3"
          aria-labelledby="decisions-title"
        >
          <div className="story-section-top">
            <span>04 / MENENTUKAN LANGKAH</span>
            <span>Dari pemahaman, ke perawatan.</span>
          </div>
          <div className="story-decisions-heading">
            <h2 id="decisions-title">
              Data yang terbaca.
              <br />
              Langkah yang
              <br />
              <em>lebih terarah.</em>
            </h2>
            <p>
              AquaSmart menghubungkan pembacaan kolam dengan ruang kendali. Tetap sederhana ketika
              Anda perlu fokus pada yang penting.
            </p>
          </div>
          <div className="story-action-list">
            <article>
              <span>AMATI</span>
              <h3>Lihat kondisi dan riwayatnya.</h3>
              <p>Pembacaan terbaru dan perubahan dari waktu ke waktu, dalam satu tempat.</p>
            </article>
            <article>
              <span>PAHAMI</span>
              <h3>Kenali batas datanya.</h3>
              <p>Sensor yang belum valid atau belum terkalibrasi tetap diberi penanda.</p>
            </article>
            <article>
              <span>TINDAKLANJUTI</span>
              <h3>Kendalikan dengan perhatian.</h3>
              <p>
                Kirim perintah pakan atau aerator, lalu periksa balasan perangkat dan kondisi alat.
              </p>
            </article>
          </div>
          <Link href="/dashboard/control" prefetch={false} className="story-text-link">
            Lihat ruang kendali <Arrow />
          </Link>
        </section>

        <section
          id="cerita-05"
          className="story-chapter story-close"
          data-chapter="4"
          aria-labelledby="close-title"
        >
          <div className="story-section-top">
            <span>05 / MULAI MERAWAT</span>
            <span>Perhatian dimulai dari mengenal.</span>
          </div>
          <div className="story-close-main">
            <span className="story-eyebrow">UNTUK KEHIDUPAN DI DALAMNYA.</span>
            <h2 id="close-title">
              Kenali airnya.
              <br />
              <em>Rawat hidupnya.</em>
            </h2>
            <p>
              Mulai dari satu kolam. Satu pembacaan.
              <br />
              Satu langkah yang lebih dipahami.
            </p>
            <div className="story-actions">
              <Link href="/dashboard" prefetch={false} className="story-button story-button-dark">
                Buka ruang budidaya <Arrow />
              </Link>
              <Link href="/jelajah" prefetch={false} className="story-text-link">
                Kenali perangkat 3D <Arrow />
              </Link>
            </div>
          </div>
          <ol className="story-footnotes" aria-label="Catatan tentang ilustrasi dan sensor">
            <li id="catatan-1">
              <span aria-hidden="true">¹</span>
              <p>
                pH 7,2 adalah contoh ilustrasi, bukan pembacaan perangkat yang terhubung. Nilai pH
                nyata memerlukan sensor air yang sesuai dan kalibrasi.
              </p>
            </li>
            <li id="catatan-2">
              <span aria-hidden="true">²</span>
              <p>
                Suhu 28,4 °C adalah contoh. Probe harus terpasang dan terendam dengan benar sebelum
                nilainya dinyatakan sebagai suhu air.
              </p>
            </li>
            <li id="catatan-3">
              <span aria-hidden="true">³</span>
              <p>
                Angka NTU dan warna pada demo adalah skenario visual. Sensor kekeruhan perlu
                kalibrasi; warna ini bukan konversi ilmiah atau prediksi kualitas air.
              </p>
            </li>
          </ol>
          <footer className="story-footer">
            <Link className="story-brand" href="/">
              AquaSmart<span>.</span>
            </Link>
            <span>Pemantauan air untuk budidaya.</span>
            <a href="#cerita-01">Kembali ke atas ↑</a>
          </footer>
        </section>
      </main>
    </StoryShell>
  )
}
