"""Build the public site from a verified, desktop-only release."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import zipfile

from art import icon, LOGO, phone, wave
from content import LANGUAGES
from privacy import policies, policy
from wishlist import COPY, signup

HERE = Path(__file__).resolve().parent
DIST = HERE.parent / 'dist'
OUT = HERE / 'build'
HOST = 'https://touch-mic-ctl-app.web.app'
VERSION = "1.4.0"
PLATFORMS = [
    ('apple', 'macOS 13+', f'TouchMic-Mac-{VERSION}.pkg'),
    ('windows', 'Windows 10 / 11', f'TouchMic-Windows-x64-{VERSION}.exe'),
    ('ubuntu', 'Ubuntu', f'TouchMic-Ubuntu-{VERSION}_all.deb'),
    ('terminal', 'Linux CLI', f'TouchMic-Linux-CLI-{VERSION}.tar.gz')
]
CHECKS = f"SHA256-{VERSION}.txt"
SECTIONS = ['features', 'downloads', 'setup', 'faq']

def download_name(filename):
    return filename.removesuffix('.exe') + '.zip' if filename.endswith('.exe') else filename

def windows_bundle(destination, filename, data, digest):
    # Distribute an offline Windows setup kit, including the original NSIS installer.
    guide = [f'TouchMic Receiver {VERSION} · Windows x64', filename, f'SHA-256  {digest}']
    for _, language, t in LANGUAGES.values():
        guide.append(f'\r\n{language} — {t["install"]}')
        for n, step in enumerate(t["steps"][1], 1):
            guide.append(f'{n}. ' + step.format(cable='VB-CABLE (https://vb-audio.com/Cable/)'))
    with zipfile.ZipFile(destination, 'w') as kit:
        kit.writestr(zipfile.ZipInfo(filename), data)
        kit.writestr(zipfile.ZipInfo('README.txt'), '\r\n'.join(guide).encode('utf-8-sig'))
        kit.writestr(zipfile.ZipInfo('LICENSE.txt'), (HERE.parent / 'LICENSE').read_bytes())

def packages():
    expected = {file: digest for digest, file in
                (line.split() for line in (DIST / CHECKS).read_text().splitlines() if line.strip())}
    sums = []
    for _, _, filename in PLATFORMS:
        package = (DIST / filename).read_bytes()
        digest = hashlib.sha256(package).hexdigest()
        if digest != expected[filename]:
            raise ValueError(f'Checksum mismatch for {filename}')
        dest = OUT / 'downloads' / download_name(filename)
        if filename.endswith('.exe'):
            windows_bundle(dest, filename, package, digest)
            digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        else:
            dest.write_bytes(package)
        sums.append(f'{digest}  {dest.name}\n')
    (OUT / 'downloads' / CHECKS).write_text(''.join(sums))

def app_releases():
    gradle = (HERE.parent / 'app/build.gradle.kts').read_text(encoding='utf-8')
    code_match = re.search(r'versionCode\s*=\s*(\d+)', gradle)
    name_match = re.search(r'versionName\s*=\s*"([^"]+)"', gradle)
    version_code = int(code_match.group(1)) if code_match else 0
    version_name = name_match.group(1) if name_match else VERSION
    candidates = [
        DIST / f'TouchMic-{version_name}.apk',
        DIST / f'TouchMic-{version_name}-preview.apk',
    ]
    apk_src = next((p for p in candidates if p.exists()), None)
    if apk_src is None or version_code <= 0:
        return
    rel_dir = OUT / 'app_releases'
    rel_dir.mkdir(parents=True, exist_ok=True)
    dest_apk = rel_dir / apk_src.name
    apk_bytes = apk_src.read_bytes()
    dest_apk.write_bytes(apk_bytes)
    apk_sha = hashlib.sha256(apk_bytes).hexdigest()
    meta = {
        'versionCode': version_code,
        'versionName': version_name,
        'apkPath': f'app_releases/{dest_apk.name}',
        'downloadUrl': f'{HOST}/app_releases/{dest_apk.name}',
        'sha256': apk_sha,
        'releaseNotes': '',
    }
    notes_file = DIST / 'app-release-notes.json'
    if notes_file.exists():
        try:
            extra = json.loads(notes_file.read_text(encoding='utf-8'))
            if isinstance(extra, dict):
                for k in ('releaseNotes', 'releaseNotesZh', 'releaseNotesJa', 'releaseNotesEn'):
                    if isinstance(extra.get(k), str):
                        meta[k] = extra[k]
        except ValueError:
            pass
    (rel_dir / 'latest.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def receiver(t, i, symbol, title, filename):
    filename = download_name(filename)
    size = (OUT / 'downloads' / filename).stat().st_size
    size = f'{size/1_000_000:.1f} MB' if size >= 1_000_000 else f'{size/1000:.0f} KB'
    ext = 'tar.gz' if filename.endswith('.tar.gz') else filename.split('.')[-1]
    links = dict(blackhole='<a href="https://existential.audio/blackhole/" target="_blank" rel="noopener">BlackHole 2ch ↗</a>',
                 cable='<a href="https://vb-audio.com/Cable/" target="_blank" rel="noopener">VB-CABLE ↗</a>')
    steps = ''.join('<li>'+step.format(**links)+'</li>' for step in t["steps"][i])
    return f"""
    <article class="package" id="{symbol}">
      {icon(symbol)}
      <div class="system"><h3>{title}</h3><p>{t["platforms"][i]}</p></div>
      <a class="file" href="/downloads/{filename}" download aria-label="{t['get']} {title}">{icon('get')}{t["get"]}</a>
      <span class="size">.{ext} · {size}</span>
      <details><summary>{t["install"]}{icon('down')}</summary><ol>{steps}</ol></details>
    </article>"""

def page(code, root=False):
    lang, language, t = LANGUAGES[code]
    canonical = HOST+('/' if root else f'/{code}/')
    alternates = ''.join(f'<link rel="alternate" hreflang="{tag}" href="{HOST}/{key}/">' for key,(tag,_,_) in LANGUAGES.items())
    options = ''.join(f'<a href="/{key}/" lang="{tag}" hreflang="{tag}" data-lang="{key}" aria-current="{str(key==code).lower()}">{label}</a>' for key,(tag,label,_) in LANGUAGES.items())
    logo = f'<a class="brand" href="#top">{LOGO}TouchMic</a>'
    nav = ''.join(f'<a href="#{id_}">{name}</a>' for id_, name in zip(SECTIONS,t["nav"]))
    features = ''.join(f'<article>{icon(symbol)}<h2>{title}</h2><p>{desc}</p></article>' for symbol,(title,desc) in zip(('touch','mic','keyboard','command'),t['features']))
    files = ''.join(receiver(t, i, *item) for i,item in enumerate(PLATFORMS))
    steps = ''.join(f'<article><span>0{i}</span><h3>{title}</h3><p>{desc}</p></article>' for i,(title,desc) in enumerate(t["setup"],1))
    faq = ''.join(f'<details><summary>{q}{icon("down")}</summary><p>{a}</p></details>' for q,a in t["faq"])
    choose = '<script src="/choose.js"></script>' if root else ''
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{choose}
<title>{t["title"]}</title>
<meta name="description" content="{t["description"]}">
<meta name="theme-color" content="#0b0d0e">
<meta property="og:title" content="{t["title"]}">
<meta property="og:description" content="{t["description"]}">
<meta property="og:type" content="website">
<meta property="og:url" content="{canonical}">
<link rel="canonical" href="{canonical}">
{alternates}<link rel="alternate" hreflang="x-default" href="{HOST}/">
<link rel="icon" href="/logo.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/touchmic.png">
<link rel="stylesheet" href="/site.css">
<script src="/site.js" defer></script>
</head>
<body id="top">
<header><div class="wrap">
    {logo}
    <nav id="nav">{nav}</nav>
    <details class="language"><summary aria-label="{t['language']}">{icon('globe')}{language}{icon('down')}</summary><div>{options}</div></details>
    <button id="toggle" aria-label="{t['menu']}" aria-controls="nav" aria-expanded="false">{icon("menu")}</button>
</div></header>
<main>
    <div class="hero">
      <div class="wave"></div>
      <div class="wrap">
        <div class="copy">
          <h1>TouchMic</h1>
          <h2>{t["tagline"]}</h2>
          <p>{t["description"]}</p>
          <div class="actions">
            <a class="primary" href="/{code}/wishlist/">{icon('android')}{COPY[code]['cta']}</a>
            <a class="secondary" href="#downloads">{icon('get')}{t["download"]}</a>
          </div>
          <div class="play">{COPY[code]["hint"]}</div>
        </div>
        {phone(t)}
      </div>
    </div>
    <section id="features" class="wrap" aria-label="{t['nav'][0]}">{features}</section>
    <section id="downloads" class="band">
      <div class="wrap">
        <h2>{t["downloads"]}</h2>
        <div class="release">v{VERSION} · {t['preview']}</div>
        <p>{t["intro"]}</p>
        <p class="notice">{t["notice"]}</p>
        <div class="files">{files}</div>
        <a class="sums" href="/downloads/{CHECKS}" download>{icon('get')}{t["checksums"]}</a>
      </div>
    </section>
    <section id="setup" class="wrap"><h2>{t["start"]}</h2><div>{steps}</div></section>
    <section id="faq" class="wrap"><h2>{t["nav"][3]}</h2><div>{faq}</div></section>
</main>
<footer class="wrap">{logo}<a href="#downloads">{t["download"]}{icon('get')}</a><a href="/{code}/privacy/">{policies[code][0]}</a></footer>
</body></html>"""

if __name__ == "__main__":
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "downloads").mkdir(parents=True)
    packages()
    app_releases()
    for file in ['site.js','site.css','choose.js','wishlist.js']:
        shutil.copyfile(HERE / file, OUT / file)
    shutil.copyfile(HERE.parent / 'receiver/packaging/assets/touchmic.png', OUT / 'touchmic.png')
    (OUT / "logo.svg").write_text(LOGO)
    (OUT / "wave.svg").write_text(wave())
    (OUT / "index.html").write_text(page("en", root=True))
    (OUT / 'wishlist').mkdir()
    (OUT / 'wishlist/index.html').write_text(signup('en', root=True))
    for code in LANGUAGES:
        (OUT / code / 'wishlist').mkdir(parents=True)
        (OUT / code / 'wishlist/index.html').write_text(signup(code))

        (OUT / code / "privacy").mkdir()
        (OUT / code / "privacy/index.html").write_text(policy(code, LANGUAGES))
        (OUT / code / "index.html").write_text(page(code))
    urls = [HOST + '/'] + [f'{HOST}/{key}/' for key in LANGUAGES]
    urls += [HOST + "/" + key + "/wishlist/" for key in LANGUAGES]
    (OUT / "sitemap.xml").write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
                                    ''.join(f'<url><loc>{url}</loc></url>' for url in urls) + '</urlset>')
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {HOST}/sitemap.xml\n")
    print(f'TouchMic {VERSION} • {len(LANGUAGES)} languages • {len(PLATFORMS)} verified downloads')
