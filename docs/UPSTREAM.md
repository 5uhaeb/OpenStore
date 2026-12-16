# Upstream source review and attribution

OpenStore's code in this repository was authored independently. **No upstream app source is vendored**. Sources investigated for technical patterns:

| Project | Source | License reported by upstream | Relevant behavior |
| --- | --- | --- | --- |
| F-Droid client | https://gitlab.com/fdroid/fdroidclient | GPL-3.0 | Open-source app catalog, provenance |
| Obtainium | https://github.com/ImranR98/Obtainium | GPL-3.0 | Track releases from upstream hosting |
| Droid-ify | https://github.com/Droid-ify/client | GPL-3.0 | Alternative F-Droid browsing UX |
| AndroidForge | https://github.com/Professional-X/AndroidForge | MIT | Android project detection and APK compilation workflow |

Do not copy GPL source into MIT OpenStore without reevaluating derivative-work obligations. Attribution is not a substitute for license compliance.

**Future integration principle:** Use documented public APIs and read-only metadata, not copied code. Redistributable licensing is only a precheck; real distribution requires checking dependency licenses, asset rights, notice obligations, signing identity, anti-malware analysis and developer claims.

**Owner identity:** GitHub username from metadata is not proof that a user claiming an OpenStore listing controls the repository. Verified ownership flow requires authorization, e.g. GitHub OAuth or an owner-authored signed OpenStore manifest. This alpha does not claim verified ownership.
