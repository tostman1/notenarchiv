# Research-only dependency evidence

These are not production dependencies or an approved redistribution bundle.
The separate lock selects cryptography 51.0.1, cffi 2.1.1 and pycparser 3.12.
Actual local Windows x64 execution used Python 3.12.13. The PyCA backend reports
`OpenSSL 4.1.1 1 Dec 2026`; this is distinct from the application's Alpine OpenSSL.

Installed wheel license texts were inspected, not merely package classifiers:

| Distribution / dist-info licenses file | SHA-256 | Finding |
| --- | --- | --- |
| cryptography / LICENSE | `3e0c7c091a948b82533ba98fd7cbb40432d6f1a9acbf85f5922d2f99a93ae6bb` | Choice of Apache or BSD |
| cryptography / LICENSE.APACHE | `aac73b3148f6d1d7111dbca32099f68d26c644c6813ae1e4f05f6579aa2663fe` | Apache-2.0 |
| cryptography / LICENSE.BSD | `602c4c7482de6479dd2e9793cda275e5e63d773dacd1eca689232ab7008fb4fb` | BSD-3-Clause, individual contributors, retain notice/disclaimer, no endorsement |
| cffi / LICENSE | `5ba24ddc57067f9249add644c3afc41a5d6dc37e23433ef759d95df370b0af63` | MIT No Attribution, exceptions for separately licensed files explicitly reserved |
| pycparser / LICENSE | `0a9e78156ae8b96caf1b4f11ac2df424b83de29736f9e757630548a6272fdf90` | BSD-3-Clause, Eli Bendersky, retain notice/disclaimer, no endorsement |

Preserve these actual texts if staging the prototype dependencies. Do not infer
that the wrapper's license covers bundled OpenSSL or CFFI native libffi code.
Exact native upstream notices, linking exceptions and wheel build-source mapping
remain a production-integration distribution gate. No Alpine execution or final
Windows installer verification is claimed. The lock also contains research-only
test/lint tools, not application runtime additions.

To reproduce locally after a locked sync, inspect
`.venv/Lib/site-packages/<distribution>.dist-info/licenses/` on Windows (the
equivalent site-packages path on Linux) and SHA-256 each file. Use
`cryptography.hazmat.backends.openssl.backend.backend.openssl_version_text()`
for the observed backend version; this observation alone is not native license
closure. Keep any future selected wheel and full notice bundle tied to its hash.
