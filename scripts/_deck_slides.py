"""Slide HTML builders for the 10-slide NTC PC7 Oral Defense Deck."""

from __future__ import annotations

import html


def footer_html(app_name: str, app_version: str, institution: str, course: str, num: int) -> str:
    """Return a consistent slide footer bar."""
    esc = html.escape
    return (
        '<div class="ftr">'
        f"<span>{esc(app_name)} v{esc(app_version)} &bull; "
        f"{esc(institution)} ({esc(course)})</span>"
        f"<span>Slide {num} / 10</span>"
        "</div>"
    )


def slides_1_to_5(
    *,
    app_name: str,
    app_version: str,
    institution: str,
    course: str,
    logo_svg: str,
    arch_svg: str,
    flow_svg: str,
    shot_light: str,
) -> str:
    """Return slides 1 through 5 (Title, Overview, Safety, Architecture, Simulator)."""
    esc = html.escape
    ftr = lambda n: footer_html(app_name, app_version, institution, course, n)  # noqa: E731
    return f"""
<section class="slide dark">
  <div class="top-rule"></div>
  <div class="hero-wrap">
    <div class="hero-logo">{logo_svg}</div>
    <div>
      <span class="pill">{esc(course)} &bull; FINAL PROJECT DEFENSE</span>
      <h1 class="hero-title">{esc(app_name)}</h1>
      <p class="hero-sub">
        <strong>Code vs. Code: Creating a Simple Virus and Developing an Antivirus</strong><br/>
        Cross-Platform Educational Malware Simulator, Cryptanalysis Lab &amp; Antivirus Workbench
      </p>
      <div class="hero-meta">
        <div><strong>Student / Presenter:</strong> Rhence Bryan G. Tavera (BSIT)</div>
        <div><strong>Program:</strong> BSIT &mdash; Information Assurance &amp; Security 1</div>
        <div><strong>Institution:</strong> {esc(institution)}</div>
        <div><strong>Release:</strong> <code>odyssey-lab</code> v{esc(app_version)}
          &bull; Win / macOS / Linux</div>
      </div>
    </div>
  </div>
  {ftr(1)}
</section>

<section class="slide">
  <div class="top-rule"></div>
  <div class="hdr">
    <h2>Motivation, Naming Motif &amp; PC7 Compliance</h2>
    <span class="kicker">01 &bull; Project Overview</span>
  </div>
  <div class="body">
    <div class="cols-2">
      <div class="card gold">
        <h3>Why &ldquo;Odyssey&rdquo;?</h3>
        <p>Named after Homer&rsquo;s <em>The Odyssey</em>, where Odysseus devised the
          <strong>Trojan Horse</strong>&mdash;the origin of the term <em>Trojan</em> in
          cybersecurity. Our emblem pairs a Trojan Horse inside a Greek Hoplite defense shield:
          studying threat behavior responsibly to engineer resilient defenses.</p>
      </div>
      <div class="card teal">
        <h3>Core Pedagogical Goal</h3>
        <p>Bridge offensive simulation and defensive engineering in one <strong>100% offline,
          zero-damage laboratory</strong>. Students observe file tampering, classical encryption,
          statistical cryptanalysis, and automated remediation without risking host files.</p>
      </div>
    </div>
    <table>
      <thead>
        <tr><th>NTC PC7 Deliverable</th><th>Odyssey Implementation</th><th>Evidence</th></tr>
      </thead>
      <tbody>
        <tr><td>Non-destructive virus behaviors</td>
          <td>Disjoint encrypted &amp; marker copies, bounded popups,
            <code>finally</code>-safe locks, logs.</td>
          <td><code>odyssey-sim</code></td></tr>
        <tr><td>Classical cryptology</td>
          <td>Caesar/ROT13, Atbash, lossless 5-bit Baconian, Keyword Substitution
            + bonus Vigen&egrave;re.</td>
          <td><code>odyssey.crypto</code></td></tr>
        <tr><td>Companion antivirus &amp; recovery</td>
          <td>3-layer scanner, auto-decryption, SHA-256 Quarantine Vault,
            live watcher, 4 report formats.</td>
          <td><code>odyssey-lab</code> / <code>odyssey-av</code></td></tr>
        <tr><td>Strict virtualized containment</td>
          <td><code>SandboxGuard</code>, cross-OS VM probe, mandatory SHA-256 snapshots,
            RA 10175 scope.</td>
          <td>59 automated tests</td></tr>
      </tbody>
    </table>
  </div>
  {ftr(2)}
</section>

<section class="slide">
  <div class="top-rule"></div>
  <div class="hdr">
    <h2>P0 Safety Architecture: Hard Containment Over Trust</h2>
    <span class="kicker">02 &bull; Safety Controls</span>
  </div>
  <div class="body">
    <div class="cols-3">
      <div class="card teal">
        <h3>1. SandboxGuard Confinement</h3>
        <ul>
          <li>Requires explicit <code>.odyssey_sandbox</code> marker file.</li>
          <li>Blocks OS roots, <code>/home</code>, <code>/etc</code>,
            <code>C:\\Windows</code>, and user home directories.</li>
          <li>Rejects symlinks &amp; canonical path-escape attacks.</li>
        </ul>
      </div>
      <div class="card gold">
        <h3>2. Non-Destructive by Default</h3>
        <ul>
          <li>Default mode leaves original student files byte-identical.</li>
          <li>Optional <code>reversible-replace</code> forces a verified SHA-256 snapshot
            in <code>.odyssey_snapshot/</code> first.</li>
          <li>Guaranteed lock release inside Python <code>finally</code> blocks.</li>
        </ul>
      </div>
      <div class="card">
        <h3>3. DoS &amp; Runtime Guardrails</h3>
        <ul>
          <li>Zero OS persistence, zero network/C2, zero privilege escalation.</li>
          <li>5 MiB scanner cap &amp; OpenDocument ZIP-bomb XML cap.</li>
          <li>Read-only Windows, macOS &amp; Linux VM environment checks.</li>
        </ul>
      </div>
    </div>
    <div class="kpi-row">
      <div class="kpi"><div class="num">100%</div>
        <div class="lbl">Offline &amp; Sandbox-Confined</div></div>
      <div class="kpi"><div class="num">SHA-256</div>
        <div class="lbl">Snapshot &amp; Vault Verification</div></div>
      <div class="kpi"><div class="num">5 MiB</div>
        <div class="lbl">Content &amp; ZIP-Bomb Cap</div></div>
      <div class="kpi"><div class="num">0</div>
        <div class="lbl">OS Persistence Hooks</div></div>
    </div>
  </div>
  {ftr(3)}
</section>

<section class="slide">
  <div class="top-rule"></div>
  <div class="hdr">
    <h2>Modular Cross-Platform System Architecture</h2>
    <span class="kicker">03 &bull; Architecture</span>
  </div>
  <div class="body">
    <div class="card" style="padding: 10px;">{arch_svg}</div>
    <div class="cols-3">
      <div class="card">
        <h3>Clean Layer Isolation</h3>
        <p>Presentation (Qt 6, Tkinter, CLI) never embeds business logic; all engines share
          typed dataclasses and P0 primitives.</p>
      </div>
      <div class="card">
        <h3>Zero Mandatory Core Deps</h3>
        <p>Pure Python 3.10+ stdlib core runs anywhere; <code>[gui]</code> adds PySide6 Qt 6,
          <code>[documents]</code> adds Office/PDF parsers.</p>
      </div>
      <div class="card">
        <h3>38+ Supported Formats</h3>
        <p>32 text/code/RTF formats, built-in stdlib <code>.odt/.ods/.odp</code>, plus
          <code>.docx/.pdf/.xlsx/.pptx</code>.</p>
      </div>
    </div>
  </div>
  {ftr(4)}
</section>

<section class="slide">
  <div class="top-rule"></div>
  <div class="hdr">
    <h2>Phase 1: Educational Simulator Studio (<code>odyssey-sim</code>)</h2>
    <span class="kicker">04 &bull; Threat Simulation</span>
  </div>
  <div class="body">
    <div class="cols-wide-img">
      <div class="stack">
        <div class="card gold">
          <h3>Phased Non-Destructive Execution</h3>
          <ul>
            <li><strong>Seed &amp; Guard:</strong> Validates sandbox marker &amp; VM context.</li>
            <li><strong>Classical Transform:</strong> Produces disjoint
              <code>*_ODYSSEY_ENCRYPTED.txt</code> &amp;
              <code>*_ODYSSEY_INFECTED.*</code> copies.</li>
            <li><strong>Forensic Artifacts:</strong> Writes marker, encrypted payload,
              manifests, and structured activity logs.</li>
            <li><strong>Opt-In Popups &amp; Temp Lock:</strong> Demonstrates visible threat
              behavior safely.</li>
          </ul>
        </div>
        <div class="card" style="padding: 8px;">{flow_svg}</div>
      </div>
      <div class="shot">
        <img src="{shot_light}" alt="Simulator Studio Light Theme" />
        <div class="cap">Simulator Studio (Marble Parchment Light) — Safety mode toggle,
          cipher controls &amp; visual run summary</div>
      </div>
    </div>
  </div>
  {ftr(5)}
</section>
"""


def slides_6_to_10(
    *,
    app_name: str,
    app_version: str,
    institution: str,
    course: str,
    shot_cipher: str,
    shot_dark: str,
    shot_settings: str,
) -> str:
    """Return slides 6 through 10 (Crypto, Antivirus, Quality, Demo, Closing)."""
    esc = html.escape
    ftr = lambda n: footer_html(app_name, app_version, institution, course, n)  # noqa: E731
    return f"""
<section class="slide">
  <div class="top-rule"></div>
  <div class="hdr">
    <h2>Classical Cryptology &amp; Friedman IoC Cryptanalysis</h2>
    <span class="kicker">05 &bull; Cryptanalysis Lab</span>
  </div>
  <div class="body">
    <div class="cols-wide-img">
      <div class="stack">
        <table>
          <thead><tr><th>Cipher</th><th>Key Space</th><th>Cryptanalytic Break</th></tr></thead>
          <tbody>
            <tr><td><strong>Caesar / ROT13</strong></td>
              <td>25 shifts</td><td>Brute force + chi-squared</td></tr>
            <tr><td><strong>Atbash</strong></td>
              <td>Fixed mirror</td><td>Zero secrecy; instant match</td></tr>
            <tr><td><strong>Baconian</strong></td>
              <td>5-bit A/B</td><td>Pattern ratio (95% conf.)</td></tr>
            <tr><td><strong>Substitution</strong></td>
              <td>26! perm.</td><td>Retains English IoC (&ge;0.052)</td></tr>
            <tr><td><strong>Vigen&egrave;re</strong></td>
              <td>26<sup>m</sup> key</td><td>Flattened IoC + column cosets</td></tr>
          </tbody>
        </table>
        <div class="card teal">
          <h3>Friedman IoC &amp; Key-Length Estimator</h3>
          <p><code>IoC = &Sigma;n<sub>i</sub>(n<sub>i</sub>-1) / N(N-1)</code> cleanly separates
            monoalphabetic Substitution (<code>0.0596</code>) from polyalphabetic Vigen&egrave;re
            (<code>0.0447</code>), where column-IoC estimates key length <code>~7</code> for
            <code>ODYSSEY</code>.</p>
        </div>
      </div>
      <div class="shot">
        <img src="{shot_cipher}" alt="Cipher Lab Frequency Chart" />
        <div class="cap">Cipher Lab — Live IoC, automatic cipher detection
          &amp; hoverable QPainter A–Z frequency chart</div>
      </div>
    </div>
  </div>
  {ftr(6)}
</section>

<section class="slide">
  <div class="top-rule"></div>
  <div class="hdr">
    <h2>Phase 2: Antivirus Workbench &amp; Forensic Recovery</h2>
    <span class="kicker">06 &bull; Defensive Engineering</span>
  </div>
  <div class="body">
    <div class="cols-wide-img">
      <div class="stack">
        <div class="card teal">
          <h3>3-Layer Detection Engine</h3>
          <ul>
            <li><strong>Layer 1 — Indicators:</strong> Deduplicated walk flags encrypted &amp;
              infected filenames and markers.</li>
            <li><strong>Layer 2 — Signatures:</strong> Matches Odyssey headers, legacy v2.2
              formats, and manifest hashes.</li>
            <li><strong>Layer 3 — Heuristics:</strong> Statistical IoC &amp; pattern analysis
              flags unknown encrypted payloads.</li>
          </ul>
        </div>
        <div class="card">
          <h3>Remediation, Vault &amp; Monitoring</h3>
          <ul>
            <li><strong>One-Click Handoff:</strong> Send any finding directly to Cipher Lab.</li>
            <li><strong>Quarantine Vault:</strong> Cross-device safe move + SHA-256
              tamper-checked Restore/Purge.</li>
            <li><strong>Live Watcher &amp; Reports:</strong> Real-time polling + HTML,
              Markdown, CSV &amp; JSON export.</li>
          </ul>
        </div>
      </div>
      <div class="shot">
        <img src="{shot_dark}" alt="Scanner and Monitor Dark Theme" />
        <div class="cap">Scanner &amp; Monitor (Aegean Obsidian) — KPIs, live filter chips,
          Finding Cards &amp; Visual Summary</div>
      </div>
    </div>
  </div>
  {ftr(7)}
</section>

<section class="slide">
  <div class="top-rule"></div>
  <div class="hdr">
    <h2>Cross-Platform Craft, Accessibility &amp; 3-OS Verification</h2>
    <span class="kicker">07 &bull; Engineering Quality</span>
  </div>
  <div class="body">
    <div class="cols-wide-img">
      <div class="stack">
        <div class="kpi-row kpi-2">
          <div class="kpi"><div class="num">59 / 59</div>
            <div class="lbl">Pytest (-W error)</div></div>
          <div class="kpi"><div class="num">90 / 90</div>
            <div class="lbl">Mypy --strict (0 ignores)</div></div>
          <div class="kpi"><div class="num">6 / 6</div>
            <div class="lbl">Win / macOS / Linux CI</div></div>
          <div class="kpi"><div class="num">3 OS</div>
            <div class="lbl">PyInstaller Release Bundles</div></div>
        </div>
        <div class="card">
          <h3>Modern Desktop Ergonomics</h3>
          <ul>
            <li>Native PySide6 Qt 6 + Tkinter fallback (<code>--backend tk</code>) + CLI.</li>
            <li>6 WCAG AA+ themes, <code>90%–140%</code> text scale, Reduce Motion
              &amp; persisted settings.</li>
            <li>Collapsible sidebar (<code>Ctrl+B</code>) &amp; instant Command Palette
              (<code>Ctrl+K</code>).</li>
          </ul>
        </div>
      </div>
      <div class="shot">
        <img src="{shot_settings}" alt="Settings and 6 WCAG Themes" />
        <div class="cap">Settings — 6 WCAG AA+ theme swatches, animated ToggleSwitch controls
          &amp; OS-native config</div>
      </div>
    </div>
  </div>
  {ftr(8)}
</section>

<section class="slide">
  <div class="top-rule"></div>
  <div class="hdr">
    <h2>Live Demonstration Roadmap (5–10 Minutes)</h2>
    <span class="kicker">08 &bull; Demo Plan</span>
  </div>
  <div class="body">
    <div class="step-grid">
      <div class="step">
        <div class="t">0:00 – 1:30</div>
        <h3>1. Safety Intro</h3>
        <p>Show <code>SandboxGuard</code>, VM check, <code>Protected</code> pill,
          and Trojan-Shield motif.</p>
      </div>
      <div class="step">
        <div class="t">1:30 – 4:00</div>
        <h3>2. Run Simulator</h3>
        <p>Seed sandbox via <code>odyssey-sim</code> (ROT13/Vigen&egrave;re); verify
          originals stay untouched.</p>
      </div>
      <div class="step">
        <div class="t">4:00 – 6:30</div>
        <h3>3. Scan &amp; Analyze</h3>
        <p>Open <code>odyssey-lab</code>, inspect Finding Cards, decrypt payload,
          hand off to Cipher Lab IoC.</p>
      </div>
      <div class="step">
        <div class="t">6:30 – 8:30</div>
        <h3>4. Recover &amp; Vault</h3>
        <p>Quarantine threats, verify SHA-256 restore/purge, and re-scan to confirm
          <strong>0 threats</strong>.</p>
      </div>
      <div class="step">
        <div class="t">8:30 – 9:30</div>
        <h3>5. Quality &amp; Ethics</h3>
        <p>Highlight 3-OS CI, standalone binaries, and RA 10175 responsible
          cybersecurity principles.</p>
      </div>
    </div>
    <div class="card gold">
      <h3>Ready-to-Run Demo Commands</h3>
      <p>
        <code>odyssey-sim --target ./odyssey_test_environment --init-sandbox --seed-samples
          --cipher vigenere --key ODYSSEY</code><br/>
        <code>odyssey-lab --target ./odyssey_test_environment</code>
      </p>
    </div>
  </div>
  {ftr(9)}
</section>

<section class="slide dark">
  <div class="top-rule"></div>
  <div class="hdr">
    <h2>Ethical Reflection (RA 10175) &amp; Questions</h2>
    <span class="kicker">09 &bull; Closing</span>
  </div>
  <div class="body">
    <div class="cols-2 stretch">
      <div class="card dark-box">
        <h3>Philippine Legal &amp; Ethical Grounding</h3>
        <ul>
          <li><strong>Republic Act No. 10175:</strong> Unauthorized access and data interference
            are criminal offenses; every run requires explicit consent and an authorized
            sandbox.</li>
          <li><strong>Cryptographic Literacy:</strong> Breaking classical ciphers with IoC proves
            why production security requires vetted standards (AES-GCM, ChaCha20-Poly1305).</li>
          <li><strong>Defense-in-Depth:</strong> Layered detection, size caps, SHA-256
            verification, and audit logging mirror real EDR architecture.</li>
        </ul>
      </div>
      <div class="card dark-box">
        <h3>Project Resources &amp; Q&amp;A</h3>
        <ul>
          <li><strong>GitHub Repo:</strong>
            <code>github.com/CodeExplorer430/odyssey-lab</code></li>
          <li><strong>Release v{esc(app_version)}:</strong> Standalone Linux, macOS &amp;
            Windows bundles + <code>SHA256SUMS.txt</code></li>
          <li><strong>Academic Deliverables:</strong> Printable Project Report PDF, Defense
            Slide Deck PDF &amp; Demo Script</li>
          <li><strong>Presenter:</strong> Rhence Bryan G. Tavera
            (BSIT, National Teachers College)</li>
        </ul>
      </div>
    </div>
    <div style="text-align: center; margin-top: 6px;">
      <span class="pill">THANK YOU &bull; OPEN FOR QUESTIONS &amp; LIVE DEMO</span>
    </div>
  </div>
  {ftr(10)}
</section>
"""
