---
slice: OPR.0.3.1.1
candidate_sha: 73603f4
artifact_type: guard
verdict: CLEAR
money_evidence: "Licence record: four entries (Eigen, InChI, libRDKithc,
  libRDKitChemDraw) carry TJ's letter 1 (option A)"
---

# Licence record (OPR.0.3.1.1, requirement 3)

Licences only; no code of any package or native library was read. Environment: the scratch venv built from `tools/rdkit_check/requirements.txt` (CPython 3.12.16, Linux x86-64).
Lead's stop rule applies: an entry that is copyleft-only or cannot be identified is flagged and goes to TJ as a lettered question. Per the lead's 01-01 note, the slice is finished around them rather than stopped.

## Result

All three distributions and every file in `rdkit.libs/` (86), `pillow.libs/` (18) and `numpy.libs/` (1) have a licence below, except the four items that need TJ:

- **Q-A. Eigen 3.4.0 is compiled into RDKit** (header-only, so it has no file of its own in `rdkit.libs`). Upstream: "Eigen is primarily MPL2 licensed" (https://gitlab.com/libeigen/eigen/-/raw/3.4.0/COPYING.README). Some Eigen files are LGPL-2.1, and RDKit's build does not appear to set `EIGEN_MPL2_ONLY`. That makes it copyleft-only (MPL-2.0 and possibly LGPL-2.1) with no permissive option, inside the RDKit wheel.
- **Q-B. InChI.** The archive RDKit downloads (README names a 2014 `INCHI-1-API.zip`, no version) has an unread licence: current InChI is MIT; v1.04 (2011) changed from LGPL-2.1 to the IUPAC/InChI-Trust licence.
- **Q-C. `libRDKithc`** is F. Murtagh's hierarchical clustering (f2c translation, `Code/ML/Cluster/Murtagh/hc.c`); the top block of that file states no licence.
- **Q-D. `libRDKitChemDraw`** (ChemDraw/CDXML library, downloaded at build): its README says BSD-3-Clause; the upstream repository has no licence file.

Each is test-only exposure: the wheel is installed only in the scratch check environment, never in the project env, the lock or the ChemKit wheel (mission R1).

## Distributions (read from dist-info METADATA, plain read)

| Distribution | Version | Licence as declared | Read from | Note |
|---|---|---|---|---|
| rdkit | 2026.9.2 | `License: BSD-3-Clause` | METADATA; the tag's `license.txt` read in full (proof/03-guard.md) | the wheel's dist-info `LICENSE.md` is MIT, Christopher Kuenneth 2022: the wheel-packaging project's own licence, not RDKit's |
| pillow | 13.0.0 | `License-Expression: MIT-CMU` | METADATA and `licenses/LICENSE` | the LICENSE file carries the bundled libraries' licences (below) |
| numpy | 2.5.5 | `License-Expression: BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0` | METADATA and `licenses/LICENSE.txt` | as published; the bundled runtime libraries are in `numpy.libs` below; TJ's numpy exception (A) covers the declared expression, including GPL-3.0 WITH GCC-exception-3.1 |

No other distribution is installed (`uv venv` installs none; `uv pip install` resolved 3 packages).

## `numpy.libs/`

| File | Upstream | Licence | Read from |
|---|---|---|---|
| `libscipy_openblas64_-4b78795a.so` | OpenBLAS (with bundled LAPACK and the libgfortran runtime), github.com/OpenMathLib/OpenBLAS | BSD-3-Clause (OpenBLAS, LAPACK); libgfortran is GPL-3.0 WITH GCC-exception-3.1 | `numpy-2.5.5.dist-info/licenses/LICENSE.txt` ("Name: OpenBLAS", "Name: GCC runtime library libgfortran"); the GPL-with-exception part is covered by TJ's numpy exception (A) |

## `pillow.libs/` (18 files)

Read from Pillow's `licenses/LICENSE` (one section per library) and its CycloneDX SBOM (`sboms/pillow-13.0.0.cdx.json`). The SBOM also lists FriBiDi (LGPL-2.1+) and libimagequant (GPL-3.0+) as Pillow components; neither has a file in `pillow.libs` or any entry in the wheel's `RECORD`, so neither is bundled.

| File | Upstream | Licence (option taken) | Section read |
|---|---|---|---|
| `libXau-154567c4.so.6.0.0` | libXau (X.Org) | MIT/X11-style (The Open Group) | XAU |
| `libxcb-9065bb12.so.1.1.0` | libxcb (X.Org) | MIT/X11-style | XCB |
| `libavif-c6062d5f.so.16.4.2` | libavif (with libaom, dav1d and libyuv code) | BSD-2-Clause (libavif); AOM BSD-2-Clause; dav1d BSD-2-Clause; libyuv BSD-3-Clause | LIBAVIF, AOM, DAV1D, LIBYUV |
| `libbrotlicommon-53534446.so.1.2.0`, `libbrotlidec-7e5462ba.so.1.2.0` | Brotli | MIT | BROTLI |
| `libfreetype-57f805ba.so.6.20.6` | FreeType 2.14.3 | dual FTL / GPL-2.0: **FreeType License (FTL) taken** (it is BSD-style with attribution) | FREETYPE2 ("you must choose one of the two licenses") |
| `libharfbuzz-fb49c9fc.so.0.61450.0` | HarfBuzz | "Old MIT" | HARFBUZZ |
| `libjpeg-6dc8d115.so.62.4.0` | libjpeg-turbo 3.2.0 | IJG licence and BSD-3-Clause (permissive, attribution) | LIBJPEG |
| `liblcms2-88eaba2f.so.2.0.19` | Little CMS 2 | MIT | LCMS2 |
| `liblzma-de26b416.so.5.8.4` | XZ Utils liblzma | public domain ("liblzma is in the public domain"; the GPL parts of xz are tools and build files that are not in the binary) | LIBLZMA |
| `libopenjp2-e530e1bf.so.2.5.4` | OpenJPEG 2.5.4 | BSD-2-Clause | OPENJPEG |
| `libpng16-1d1ba958.so.16.58.0` | libpng | PNG Reference Library License v2 (zlib-style) | LIBPNG |
| `libsharpyuv-0066295b.so.0.1.2`, `libwebp-51b0b3f7.so.7.2.0`, `libwebpdemux-9fe2abcc.so.2.0.17`, `libwebpmux-8fb1c9f6.so.3.1.2` | libwebp 1.6.0 | BSD-3-Clause | LIBWEBP |
| `libtiff-20b7e810.so.6.3.0` | libtiff 4.7.2 | libtiff licence (permissive, BSD-like) | LIBTIFF |
| `libzstd-40ad5e7e.so.1.5.7` | Zstandard | dual BSD / GPL-2.0: **BSD taken** | ZSTD ("BSD License") |

Permissive licences that are not on the project list (MIT-CMU, FTL, IJG, libpng, libtiff, public domain) are recorded as allowed under TJ's Q-1 answer for Pillow (mission section 2).

## `rdkit.libs/` (86 files)

The wheel (`rdkit-2026.9.2`) carries no third-party licence file. Upstreams were identified from RDKit's `External/` directory at `Release_2026_09_2` (names and READMEs and CMake download lines), and each licence was read at the upstream's licence file (raw.githubusercontent.com and project pages, by a web-fetch helper, licence text only) or, for RDKit's own modules, from the tag's `license.txt` (BSD-3-Clause, read in full). Where a row says "master" or "branch", the file was read on that branch, not at the tag RDKit pins.

| File | Component | Licence | Flag |
|---|---|---|---|
| `libRDKitAbbreviations-aa29f6e7.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitAlignment-5c428dcb.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitAvalonLib-b6579d75.so.1` | RDKit's wrapper of Avalon | BSD-3-Clause (RDKit); resolved |  |
| `libRDKitCIPLabeler-36433194.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitCatalogs-49bf653b.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitChemDraw-f9c4b3f0.so.1` | ChemDraw/CDXML library, Glysade/RevvitySignals chemdraw v1.0.14, downloaded at build | BSD-3-Clause claimed by its README; no licence file found; UNVERIFIED | D |
| `libRDKitChemReactions-aff89bda.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitChemTransforms-603784ee.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitChemicalFeatures-76aec2f1.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitDataStructs-09508131.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitDepictor-df8aa6b0.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitDeprotect-a04154b5.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitDescriptors-71e53733.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitDetermineBonds-91fc8b73.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitDistGeomHelpers-8d3be467.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitDistGeometry-1fecdb5e.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitEHTLib-eebbc317.so.1` | YAeHMOP, github.com/greglandrum/yaehmop v2025.03.2 | BSD-2-Clause; resolved |  |
| `libRDKitEigenSolvers-4b0fa0cc.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitEnumerateStereoisomers-a9043159.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitFMCS-a2e67e52.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitFileParsers-31659b7b.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitFilterCatalog-6e576274.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitFingerprints-52ed4a46.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitForceField-6b9d858b.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitForceFieldHelpers-bcb1f5d6.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitFragCatalog-ee4dea93.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitFreeSASALib-94f32ad4.so.1` | RDKit's wrapper of FreeSASA | BSD-3-Clause (RDKit); resolved |  |
| `libRDKitGaussianShape-146aac72.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitGeneralizedSubstruct-37a63149.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitGenericGroups-5f2270a2.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitGraphMol-a264b352.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitInchi-9c1ccd1b.so.1` | InChI (IUPAC / InChI Trust), downloaded at build | MIT for current releases; v1.04-era IUPAC/InChI-Trust licence; v1.03 and older LGPL-2.1. The licence of the archive RDKit downloads was not read; PARTLY RESOLVED | B |
| `libRDKitInfoTheory-ca1b4c44.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMMPA-daf034c2.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMarvinParser-592373df.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMolAlign-153eeefc.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMolCatalog-d777d8ae.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMolChemicalFeatures-10e4922e.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMolDraw2D-b8680514.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMolEnumerator-406f7c53.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMolHash-95a5ffe9.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMolInteractionFields-7a53fa80.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMolInterchange-a1b70d66.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMolProcessing-cb1e61af.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMolStandardize-f69e70d9.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitMolTransforms-1c8d9525.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitO3AAlign-dfd4beda.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitOptimizer-a8dcd80a.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitPartialCharges-57e67b53.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitPubChemShape-fc37243c.so.1` | RDKit's wrapper of PubChem shape | BSD-3-Clause (RDKit); resolved |  |
| `libRDKitRDBoost-bd72618b.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitRDChemDrawLib-464aec78.so.1` | RDKit wrapper over the ChemDraw library | BSD-3-Clause (RDKit); links the library above; see libRDKitChemDraw | D |
| `libRDKitRDChemDrawReactionLib-cde7607c.so.1` | RDKit wrapper over the ChemDraw library | BSD-3-Clause (RDKit); links the library above; see libRDKitChemDraw | D |
| `libRDKitRDGeneral-d1611b4c.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitRDGeometryLib-3e7e835a.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitRDInchiLib-d3a42b57.so.1` | RDKit's wrapper of InChI | BSD-3-Clause (RDKit); links the InChI code above; see libRDKitInchi | B |
| `libRDKitRDStreams-c6bb6ec2.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitRGroupDecomposition-75ca3d8c.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitRascalMCES-088ba2ac.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitReducedGraphs-0ebdc7b5.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitRingDecomposerLib-5220397a.so.1` | RingDecomposerLib, github.com/rareylab/RingDecomposerLib v1.1.3_rdkit | BSD-3-Clause; resolved |  |
| `libRDKitSLNParse-6a5dbfe6.so.1` | RDKit code carrying a Novartis header | BSD-3-Clause (Novartis, header text); resolved |  |
| `libRDKitScaffoldNetwork-a733e9dc.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitShapeHelpers-61fe3069.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitSimDivPickers-3b61397c.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitSmilesParse-690341a3.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitSubgraphs-7889c834.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitSubstructLibrary-55ae09f2.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitSubstructMatch-1808682d.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitSynthonSpaceSearch-328e11a0.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitTautomerQuery-8a8856fe.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitTrajectory-f717db67.so.1` | RDKit's own module | BSD-3-Clause (RDKit license.txt at the tag); resolved (blanket: the tag's licence file; per-file headers not all read) |  |
| `libRDKitavalon_clib-30bc0e49.so.1` | Avalon Toolkit, github.com/rdkit/ava-formake 2.0.5-pre.3 | BSD-3-Clause (Novartis wording); resolved (read on the branch, not the tag) |  |
| `libRDKitcoordgen-756d6062.so.1` | CoordGen, github.com/schrodinger/coordgenlibs v3.0.2 | BSD-3-Clause; resolved (read on master) |  |
| `libRDKitfreesasa_clib-078c2f01.so.1` | FreeSASA, freesasa.github.io | MIT; resolved (project page statement) |  |
| `libRDKitga-038ff72f.so.1` | RDKit External/GA, Gareth Jones, Glysade LLC | BSD (file header: 'covered by the terms of the BSD license'; RDKit license.txt); resolved (one file header read) |  |
| `libRDKithc-e3607d29.so.1` | Murtagh hierarchical clustering (Code/ML/Cluster/Murtagh/hc.c), an f2c translation | no licence stated in the file's top block; UNIDENTIFIED | C |
| `libRDKitmaeparser-3c8e99b7.so.1` | maeparser, github.com/schrodinger/maeparser v1.3.3 | MIT; resolved (read on master) |  |
| `libRDKitpubchem_align3d-0b0747f1.so.1` | PubChem align3d, github.com/ncbi/pubchem-align3d | US Government work (public domain notice); resolved; permissive, not on the list, allowed under Q-1 |  |
| `libboost_iostreams-a6655417.so.1.85.0` | Boost 1.85.0, boost.org | BSL-1.0; resolved (licence text header read at boost.org) |  |
| `libboost_numpy312-67106888.so.1.85.0` | Boost 1.85.0, boost.org | BSL-1.0; resolved (licence text header read at boost.org) |  |
| `libboost_python312-ed6a74e7.so.1.85.0` | Boost 1.85.0, boost.org | BSL-1.0; resolved (licence text header read at boost.org) |  |
| `libboost_random-3da82ab7.so.1.85.0` | Boost 1.85.0, boost.org | BSL-1.0; resolved (licence text header read at boost.org) |  |
| `libboost_regex-698c79a6.so.1.85.0` | Boost 1.85.0, boost.org | BSL-1.0; resolved (licence text header read at boost.org) |  |
| `libboost_serialization-bb58c08f.so.1.85.0` | Boost 1.85.0, boost.org | BSL-1.0; resolved (licence text header read at boost.org) |  |
| `libboost_wserialization-f1b355ed.so.1.85.0` | Boost 1.85.0, boost.org | BSL-1.0; resolved (licence text header read at boost.org) |  |

Other third-party code compiled into the RDKit libraries (no file of its own): **Eigen 3.4.0** (MPL-2.0 primary; see Q-A). **better_enums 0.11.3** (header-only, fetched in RDKit's top-level `CMakeLists.txt` at the tag; BSD-2-Clause per its `LICENSE.md`, read through the GitHub API; found by the slice 01 audit). The YAeHMOP wrapper's upstream `license.txt` at v2025.03.2 is BSD-2-Clause (an older SourceForge page lists GPL-2.0 for the pre-GitHub versions; RDKit downloads the GitHub version). Avalon: the README names the 1.2.0 SourceForge tarball, but `CMakeLists.txt` builds 2.0.5-pre.3 from `rdkit/ava-formake` (BSD-3-Clause, Novartis); the SourceForge 1.2.0 page says only "BSD License". libRDKitSLNParse's header carries the Novartis BSD-3 text. `External/GA` headers name Gareth Jones, Glysade LLC, BSD.

## Lettered questions for TJ

- **A.** Eigen 3.4.0 (MPL-2.0, and possibly LGPL-2.1 files) is compiled into the RDKit wheel that the test-only check environment installs. May it stay (recommended: yes, since nothing of it enters ChemKit's runtime, wheel or lock), or should the differential tests run another way?
- **B.** InChI: the licence of the archive RDKit downloads is unread (LGPL-2.1 before v1.04, the IUPAC/InChI-Trust licence after, MIT now). Accept on the strength of the current MIT and the v1.04 change, or should the archive's own licence be read first?
- **C.** `libRDKithc` (Murtagh clustering, f2c) states no licence. Accept as part of BSD-3-Clause RDKit's own tree, or hold?
- **D.** `libRDKitChemDraw`: BSD-3-Clause is claimed in its README but no licence file exists upstream. Accept the README claim?

Recommendation for all four: accept for the test-only environment, since nothing here is linked into ChemKit and the check environment is never the project env.

## Addendum (OPR.0.3.1.4, lead ruling 01-01 03:05Z): test runner and ChemKit's own dependencies

The check environment could not import `eta_chemkit` (no pytest, no pydantic). `tools/rdkit_check/requirements.txt` now also pins, hashed and at the versions `uv.lock` holds, pytest, pydantic and their resolved dependencies (10 distributions; `eta_chemkit` itself comes from `src/` on `PYTHONPATH`, nothing installed). All ten are in the project's own licence gate (same versions, same licences, gate passes with an unchanged allow-list). Licences read from each dist-info `METADATA` field in the rebuilt scratch venv (plain read, licence fields only):

| Distribution | Version | Licence as declared |
|---|---|---|
| pytest | 9.2.0 | `License-Expression: MIT` |
| pydantic | 2.14.4 | `License-Expression: MIT` |
| pydantic-core | 2.50.5 | `License-Expression: MIT` |
| annotated-types | 0.8.0 | `License-Expression: MIT` |
| typing-extensions | 4.16.0 | `License-Expression: PSF-2.0` (TJ's named exception, ChemKit Q5 "A") |
| typing-inspection | 0.4.5 | `License-Expression: MIT` |
| iniconfig | 2.3.1 | `License-Expression: MIT` |
| packaging | 26.4 | `License-Expression: Apache-2.0 OR BSD-2-Clause` (either; both allowed) |
| pluggy | 1.7.0 | `License: MIT` |
| pygments | 2.21.1 | `License-Expression: BSD-2-Clause` |

No copyleft-only or unidentified entry. The install with `--require-hashes` exited 0 (0.27 s, 39 MB).
