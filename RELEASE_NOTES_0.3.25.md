# Cevita / 能力进化体 0.3.25

Release date: 2026-07-16

## What changed

- Added a real cross-platform Python installer for Windows, macOS and Linux.
- Added macOS/Linux shell launchers instead of documenting files that were not present.
- Added one reliable test runner that sets the local module path before every regression test.
- Fixed MCP smoke-test discovery after the Cevita plugin moved into the personal Codex marketplace/cache.
- Added release-distribution evidence: platform labels, SHA256 values, package sizes and a website download manifest.
- Added a homepage download-center overlay without redesigning the Chairman-approved wisdom-tree visual.
- Added a Web/PWA route for HarmonyOS, Android and iOS; this is not represented as a native `.hap`, `.apk` or App Store build.

## Honest platform boundary

- Windows: universal tester package with PowerShell and Python installers.
- macOS: universal tester package with Python and shell installers.
- Linux: universal tester package with Python and shell installers.
- HarmonyOS / Android / iOS: installable Web/PWA experience and offline web package; no native signed store package is claimed in this release.
