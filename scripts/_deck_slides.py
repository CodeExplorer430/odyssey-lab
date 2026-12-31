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
    test_count: int = 80,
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
          <td>{test_count} automated tests</td></tr>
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
