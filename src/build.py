#!/usr/bin/env python3
"""Build Nightfall for DBeaver.

    python3 src/build.py            # build the plugin and the update site in docs/
    python3 src/build.py --no-p2    # only generate and check the sources
    python3 src/build.py --rescan   # refresh known_ids.txt from the installed DBeaver

Needs Python 3 and a DBeaver install, which ships the p2 publisher and a JRE.
Set DBEAVER_HOME if DBeaver is not in /Applications.

Build steps adapted from jeremiealvin/dbeaver-catppuccin (MIT).
"""

import glob
import os
import re
import shutil
import string
import subprocess
import sys
import tempfile
import zipfile

from palette import COLORS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

NAME = "Nightfall"
TITLE = "Nightfall for DBeaver"
BUNDLE_ID = "io.github.mathieukvogt.dbeaver.nightfall"
FEATURE_ID = BUNDLE_ID + ".feature"
# macOS only switches native controls to dark if the id contains "dark"
THEME_ID = BUNDLE_ID + ".dark"
# p2 caches by version, so bump this for every release
VERSION = "1.0.0"
PROVIDER = "mathieukvogt"
REPO_URL = "https://github.com/mathieukvogt/dbeaver-nightfall"

BUNDLE_DIR = os.path.join(ROOT, "bundle", BUNDLE_ID)
FEATURE_DIR = os.path.join(ROOT, "feature", FEATURE_ID)
BUILD_DIR = os.path.join(ROOT, "build")
SITE_DIR = os.path.join(ROOT, "docs")
KNOWN_IDS = os.path.join(HERE, "known_ids.txt")

DBEAVER_HOME = os.environ.get(
    "DBEAVER_HOME", "/Applications/DBeaver.app/Contents/Eclipse")

# Eclipse's base dark sheet per OS, and the suffix of our stub for it
OS_SHEETS = {
    "macosx": ("e4-dark_mac.css", "mac"),
    "win32": ("e4-dark_win.css", "win"),
    "linux": ("e4-dark_linux.css", "linux"),
}

# macOS lightens column headers by about 16% (#161b22 shows up as #3f444c),
# so start from the darkest background there.
MAC_EXTRA = """
Table, Tree, .MPart Table, .MPart Tree,
Composite > Table, Composite > Tree, .View Table, .View Tree {
    swt-header-background-color: $inset;
}
"""

ERD_ACCENTS = ["blue_mid", "purple", "green", "orange", "cyan", "pink", "yellow"]

# (text, background, minimum contrast ratio)
CONTRAST = [
    ("fg", "canvas", 4.5), ("fg", "inset", 4.5), ("fg", "overlay", 4.5),
    ("fg", "neutral", 4.5), ("fg", "selection", 4.5),
    ("fg_soft", "canvas", 4.5), ("fg_muted", "canvas", 4.5),
    ("fg_muted", "overlay", 4.5), ("fg_muted", "inset", 4.5),
    ("red_light", "canvas", 4.5), ("blue", "canvas", 4.5),
    ("blue_pale", "canvas", 4.5), ("purple", "canvas", 4.5),
    ("purple_mid", "canvas", 4.5), ("orange", "canvas", 4.5),
    ("green_light", "canvas", 4.5), ("red_pale", "canvas", 4.5),
    ("accent", "canvas", 4.5), ("yellow", "canvas", 4.5), ("red", "canvas", 4.5),
    ("fg_dim", "inset", 3.0), ("fg_dim", "canvas", 3.0),
    ("fg_subtle", "canvas", 3.0),
]


def rgb(color):
    return [int(color[i:i + 2], 16) for i in (1, 3, 5)]


def blend(top, bottom, alpha):
    """top over bottom at the given opacity (Eclipse colours have no alpha)."""
    return "#%02x%02x%02x" % tuple(
        round(t * alpha + b * (1 - alpha)) for t, b in zip(rgb(top), rgb(bottom)))


def luminance(color):
    def channel(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb(color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def all_colors():
    """The palette plus the tints mixed from it."""
    c = dict(COLORS)
    base = c["canvas"]
    c.update({
        "line_hl": blend(c["fg_subtle"], base, 0.10),
        "list_hover": blend(c["fg_subtle"], base, 0.10),
        "list_sel": blend(c["fg_subtle"], base, 0.40),
        "word_hl": blend(c["fg_subtle"], base, 0.50),
        "word_hl_strong": blend(c["fg_subtle"], base, 0.30),
        "find_hl": blend(c["yellow_bright"], base, 0.50),
        "find_scope": blend(c["blue_mid"], base, 0.18),
        "row_alt": blend(c["overlay"], base, 0.50),
        "cell_new": blend(c["green"], base, 0.20),
        "cell_modified": blend(c["yellow"], base, 0.22),
        "cell_deleted": blend(c["red"], base, 0.20),
        "cell_error": blend(c["red"], base, 0.35),
        "cell_matched": blend(c["accent"], base, 0.25),
        "cell_readonly": blend(c["fg_subtle"], base, 0.10),
        "txn_committed": blend(c["green"], base, 0.15),
        "txn_transaction": blend(c["yellow"], base, 0.15),
        "txn_reverted": blend(c["red"], base, 0.15),
        "nav_new": blend(c["green"], base, 0.16),
        "nav_modified": blend(c["yellow"], base, 0.16),
        "nav_statistics": blend(c["accent"], base, 0.12),
        "erd_primary": blend(c["purple"], base, 0.22),
        "erd_assoc": blend(c["cyan"], base, 0.18),
        "erd_notes": blend(c["yellow"], base, 0.16),
        "ai_bg": blend(c["purple_mid"], base, 0.12),
        "fk_hl": blend(c["orange"], base, 0.35),
    })
    for i, name in enumerate(ERD_ACCENTS, start=1):
        c["erd_h%d" % i] = blend(c[name], base, 0.22)
    return c


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def render():
    colors = all_colors()
    values = dict(colors)
    # preference blocks want "R,G,B" instead of hex
    values.update({k + "_rgb": "%d,%d,%d" % tuple(rgb(v)) for k, v in colors.items()})

    css_dir = os.path.join(BUNDLE_DIR, "css")
    shutil.rmtree(css_dir, ignore_errors=True)
    template = open(os.path.join(HERE, "theme.css.tmpl"), encoding="utf-8").read()
    write(os.path.join(css_dir, "nightfall.css"),
          string.Template(template).substitute(values))

    themes = []
    for os_name, (base_sheet, suffix) in OS_SHEETS.items():
        stub = (
            '@import url("platform:/plugin/org.eclipse.ui.themes/css/%s");\n'
            '@import url("platform:/plugin/%s/css/nightfall.css");\n'
        ) % (base_sheet, BUNDLE_ID)
        if os_name == "macosx":
            stub += string.Template(MAC_EXTRA).substitute(values)
        write(os.path.join(css_dir, "nightfall_%s.css" % suffix), stub)
        themes.append(
            '      <theme id="%s" label="%s" os="%s"\n'
            '             basestylesheeturi="css/nightfall_%s.css"/>'
            % (THEME_ID, NAME, os_name, suffix))

    # Eclipse-BundleShape: dir, because the @import between bundles needs the
    # bundle unpacked
    write(os.path.join(BUNDLE_DIR, "META-INF", "MANIFEST.MF"), "\n".join([
        "Manifest-Version: 1.0",
        "Bundle-ManifestVersion: 2",
        "Bundle-Name: %s" % TITLE,
        "Bundle-SymbolicName: %s;singleton:=true" % BUNDLE_ID,
        "Bundle-Version: %s" % VERSION,
        "Bundle-Vendor: %s" % PROVIDER,
        "Require-Bundle: org.eclipse.e4.ui.css.swt.theme",
        "Eclipse-BundleShape: dir",
        "Automatic-Module-Name: %s" % BUNDLE_ID,
        "",
    ]))

    write(os.path.join(BUNDLE_DIR, "plugin.xml"), (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<?eclipse version="3.4"?>\n'
        '<plugin>\n'
        '   <extension point="org.eclipse.e4.ui.css.swt.theme">\n'
        '%s\n'
        '   </extension>\n'
        '</plugin>\n') % "\n".join(themes))

    write(os.path.join(FEATURE_DIR, "feature.xml"), (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<feature id="%s" label="%s" version="%s" provider-name="%s">\n'
        '   <description url="%s">\n'
        '      Nightfall, a dark theme for DBeaver.\n'
        '   </description>\n'
        '   <license url="https://opensource.org/licenses/MIT">\n'
        '      MIT License, see the LICENSE file in the repository.\n'
        '   </license>\n'
        '   <plugin id="%s" download-size="0" install-size="0" version="0.0.0" unpack="true"/>\n'
        '</feature>\n') % (FEATURE_ID, TITLE, VERSION, PROVIDER, REPO_URL, BUNDLE_ID))


def installed_ids():
    """Every colour id the installed DBeaver knows, or None without an install."""
    plugins = os.path.join(DBEAVER_HOME, "plugins")
    themes = glob.glob(os.path.join(plugins, "org.eclipse.ui.themes_*"))
    if not themes:
        return None
    ids = set()

    # declared in plugin.xml
    def scan(xml):
        for tag in re.findall(r"<colorDefinition\b(.*?)>", xml, flags=re.S):
            found = re.search(r'\bid="([^"]+)"', tag)
            if found:
                ids.add(found.group(1))

    for entry in os.listdir(plugins):
        path = os.path.join(plugins, entry)
        for name in ("plugin.xml", "fragment.xml"):
            if os.path.isdir(path):
                if os.path.exists(os.path.join(path, name)):
                    scan(open(os.path.join(path, name), encoding="utf-8",
                              errors="replace").read())
            elif entry.endswith(".jar"):
                try:
                    with zipfile.ZipFile(path) as z:
                        if name in z.namelist():
                            scan(z.read(name).decode("utf-8", "replace"))
                except zipfile.BadZipFile:
                    pass

    # created by Eclipse's own stylesheets, not declared anywhere
    for root, _, files in os.walk(os.path.join(themes[0], "css")):
        for name in files:
            if name.endswith(".css"):
                css = open(os.path.join(root, name), encoding="utf-8").read()
                css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
                ids |= {i.replace("-", ".") for i in
                        re.findall(r"ColorDefinition#([A-Za-z0-9_-]+)", css)}
    return ids


def rescan():
    ids = installed_ids()
    if ids is None:
        sys.exit("no DBeaver install at %s (set DBEAVER_HOME)" % DBEAVER_HOME)
    write(KNOWN_IDS, "\n".join(sorted(ids)) + "\n")
    print("known_ids.txt: %d colour ids" % len(ids))


def check():
    """A colour id that is misspelled or missing is silently ignored by
    Eclipse, so catch it here."""
    for name, value in COLORS.items():
        assert re.fullmatch(r"#[0-9a-f]{6}", value), "bad colour %s=%s" % (name, value)
    assert "dark" in THEME_ID

    colors = all_colors()
    for fg, bg, minimum in CONTRAST:
        ratio = contrast(colors[fg], colors[bg])
        assert ratio >= minimum, "%s on %s is only %.2f:1" % (fg, bg, ratio)

    known = set(open(KNOWN_IDS).read().split())
    assert known, "known_ids.txt is empty, run --rescan"
    installed = installed_ids()
    if installed is not None:
        new = installed - known
        assert not new, "DBeaver has new colour ids, run --rescan: %s" % sorted(new)

    css = open(os.path.join(BUNDLE_DIR, "css", "nightfall.css"), encoding="utf-8").read()
    assert "$" not in css, "unresolved placeholder"
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    assert css.count("{") == css.count("}"), "unbalanced braces"

    covered = {i.replace("-", ".") for i in
               re.findall(r"ColorDefinition#([A-Za-z0-9_-]+)", css)}
    assert covered <= known, "unknown ids: %s" % sorted(covered - known)
    assert known <= covered, "ids not covered: %s" % sorted(known - covered)

    for value in re.findall(r"(?<![-\w])color:\s*([^;]+);", css):
        assert re.fullmatch(r"#[0-9a-f]{6}|unset", value.strip()), "bad colour %r" % value
    for key, value in re.findall(r"'([\w.]+)=([^']*)'", css):
        assert value in ("true", "false") or re.fullmatch(r"\d{1,3},\d{1,3},\d{1,3}", value), \
            "preference %s is not R,G,B: %r" % (key, value)
    return len(known)


def jar(src_dir, out_path):
    """Zip a folder with MANIFEST.MF as the first entry."""
    entries = []
    for root, _, files in os.walk(src_dir):
        for name in files:
            if name != ".DS_Store":
                full = os.path.join(root, name)
                entries.append((full, os.path.relpath(full, src_dir)))
    entries.sort(key=lambda e: (e[1] != "META-INF/MANIFEST.MF", e[1]))
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        for full, rel in entries:
            z.write(full, rel)


def publish():
    shutil.rmtree(BUILD_DIR, ignore_errors=True)
    source = os.path.join(BUILD_DIR, "source")
    os.makedirs(os.path.join(source, "plugins"))
    os.makedirs(os.path.join(source, "features"))
    jar(BUNDLE_DIR, os.path.join(source, "plugins", "%s_%s.jar" % (BUNDLE_ID, VERSION)))
    jar(FEATURE_DIR, os.path.join(source, "features", "%s_%s.jar" % (FEATURE_ID, VERSION)))

    # without a category nothing shows up in "Install New Software"
    write(os.path.join(source, "site.xml"), (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<site>\n'
        '   <feature url="features/%s_%s.jar" id="%s" version="%s">\n'
        '      <category name="nightfall"/>\n'
        '   </feature>\n'
        '   <category-def name="nightfall" label="%s">\n'
        '      <description>A dark theme for DBeaver.</description>\n'
        '   </category-def>\n'
        '</site>\n') % (FEATURE_ID, VERSION, FEATURE_ID, VERSION, TITLE))

    plugins = os.path.join(DBEAVER_HOME, "plugins")
    launchers = sorted(glob.glob(os.path.join(plugins, "org.eclipse.equinox.launcher_*.jar")))
    if not launchers:
        sys.exit("no Equinox launcher in %s (set DBEAVER_HOME)" % plugins)
    # use DBeaver's own JRE; /usr/bin/java on macOS is only a stub
    java = next((p for p in (
        os.path.join(DBEAVER_HOME, "jre", "Contents", "Home", "bin", "java"),
        os.path.join(DBEAVER_HOME, "jre", "bin", "java"),
    ) if os.path.exists(p)), None) or shutil.which("java")
    if not java:
        sys.exit("no Java runtime found")

    shutil.rmtree(SITE_DIR, ignore_errors=True)
    os.makedirs(SITE_DIR)
    # separate configuration dir so the publisher does not write into DBeaver
    config = tempfile.mkdtemp(prefix="nightfall-p2-")
    try:
        result = subprocess.run([
            java, "-jar", launchers[-1],
            "-application", "org.eclipse.equinox.p2.publisher.UpdateSitePublisher",
            "-configuration", config,
            "-metadataRepository", "file:" + SITE_DIR,
            "-artifactRepository", "file:" + SITE_DIR,
            "-metadataRepositoryName", TITLE,
            "-artifactRepositoryName", TITLE,
            "-source", source,
            "-categoryQualifier", BUNDLE_ID,
            "-compress", "-publishArtifacts", "-nosplash",
        ], capture_output=True, text=True)
    finally:
        shutil.rmtree(config, ignore_errors=True)
    if result.returncode != 0 or not os.path.exists(os.path.join(SITE_DIR, "content.jar")):
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        sys.exit("p2 publishing failed")

    # for GitHub Pages
    write(os.path.join(SITE_DIR, ".nojekyll"), "")
    write(os.path.join(SITE_DIR, "index.html"), (
        '<!doctype html>\n'
        '<meta charset="utf-8">\n'
        '<title>%s</title>\n'
        '<p>This is the update site of %s. To install the theme, paste this '
        'address into Help &gt; Install New Software in DBeaver.</p>\n'
        '<p><a href="%s">%s</a></p>\n') % (TITLE, TITLE, REPO_URL, REPO_URL))

    # same site as a zip, for installing without internet
    archive = os.path.join(BUILD_DIR, "dbeaver-nightfall-%s-p2.zip" % VERSION)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(SITE_DIR):
            for name in files:
                if name.endswith(".jar"):
                    full = os.path.join(root, name)
                    z.write(full, os.path.relpath(full, SITE_DIR))
    return archive


def main():
    if "--rescan" in sys.argv:
        rescan()
        return
    render()
    print("sources ok, %d colour ids covered, version %s" % (check(), VERSION))
    if "--no-p2" in sys.argv:
        return
    archive = publish()
    print("update site: %s" % SITE_DIR)
    print("offline zip: %s" % archive)


if __name__ == "__main__":
    main()
