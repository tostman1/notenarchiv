# WP-61d · forScore interoperability feasibility

**2026-12-09 · EX-15 · Documentation study.** DEC-22 approved the local
filename-reference implementation on 2026-12-10. Device acceptance remains
open. [forScore support and current version](https://forscore.co/portal/).

## Supported exchange mechanisms

| Need | Official support and limits |
| --- | --- |
| Import music | The Files picker supports selecting and importing multiple PDFs, including local files. The system Share sheet and iPad drag and drop also support import. Import the files themselves. A filesystem folder is a transport container and does not become a forScore collection. [Adding files](https://forscore.co/documentation/adding-files/), [Files picker](https://forscore.co/documentation/the-files-app/), [Drag and drop](https://forscore.co/documentation/drag-drop/) |
| Metadata | The metadata panel can fetch embedded PDF Title, Author, Subject and Keywords as title, composer, genre and tags. Backups exposes CSV library metadata import/export. Bookmarks uses a separate mapped CSV/TSV workflow. The native iOS Open In integration can pass documented metadata keys with a PDF. The web application can use PDF fields and a manifest without a native companion. Treat CSV field matching and bulk behavior as device checks before advertising them. [PDF metadata](https://forscore.co/developers-pdf-metadata/), [Metadata panel](https://forscore.co/documentation/metadata/), [Backups CSV](https://forscore.co/documentation/backups/), [Open In](https://forscore.co/developers-open-in/) |
| Setlists and order | The vendor documents **Open Setlist XML** with `.4ss` extension from version 12. It references imported PDF filenames, or filenames and bookmark titles. Explicit placeholders can preserve missing positions. Since 14.3, a documented `data` attribute can embed a Base64 PDF, which forScore writes under a collision-adjusted filename. Test the order in manual sort, repeated entries and reimport behavior. The same extension is also used for forScore's own shared setlists, whose container is separate from the documented XML. [Open Setlist XML and file types](https://forscore.co/developers-file-types/), [Setlists](https://forscore.co/documentation/setlists/) |
| Individual contents and bookmarks | Offer a standalone PDF for each approved musical selection. For a merged full folder, PDF outlines provide navigation and a starting point for bookmark import. A page bookmark jumps to a page. An item bookmark has a start and end, can carry metadata and can appear independently in a setlist. A mapped CSV/TSV index can supply explicit ranges. Check page ranges on the exported PDF, including front matter and reserve pages. [Bookmarks](https://forscore.co/documentation/bookmarks/), [Importing PDF outlines](https://forscore.co/kb/importing-bookmarks/) |
| Participant-specific folders | A participant can receive their own PDF folder, or import separate PDFs and their setlist. forScore can share a setlist with referenced scores and optional extras, or a merged PDF. Its own `.4sc` covers score metadata and editable annotations, and `.4sb` covers app backup or archive. Treat these app-generated containers as user-operated exchange with forScore. The public XML contract is the scope for third-party setlist generation. The forScore URL scheme addresses existing library items and supports navigation. [Sharing setlists](https://forscore.co/kb/sharing-setlists/), [File types](https://forscore.co/developers-file-types/), [URL scheme](https://forscore.co/developers-automation/) |
| Updates and identity | Most import paths offer an explicit same-filename Overwrite option. forScore documents replacing the PDF while retaining its app data. A title edit can also rename the underlying file unless the setting is disabled. Preservation of app data does not reposition markings to revised measures. Treat changed page order, crop or layout as a new document and check references and markings in forScore. [Replacing a PDF](https://forscore.co/kb/live-replace/), [Filename behavior](https://forscore.co/documentation/metadata/) |
| Local and offline use | Download from the existing authenticated local application into Files. An existing controlled LAN share or connected storage device can also deliver the package. Files can extract a ZIP locally. Nearby Apple devices can use AirDrop, and a strictly offline acceptance run must block its internet fallback. Once the PDFs are imported, check use after disconnecting from the LAN and internet. [Apple file transfer](https://support.apple.com/en-euro/guide/ipad/ipad8139864c/ipados), [ZIP extraction](https://support.apple.com/en-gb/102532), [AirDrop](https://support.apple.com/en-euro/guide/mac-help/mh35868/mac/27) |

## Smallest useful delivery after approval

Use the existing authorized export, resolver and immutable snapshot for one
participant. Start with the existing ordered reading PDF, adding PDF outlines
for each piece if needed. When individual library items are required, package
one PDF per approved resolved musical selection, an Open Setlist XML file and
an archive-owned manifest in a local ZIP. After extraction in Files, import the
PDFs in bulk and then import the `.4ss`. Use filename references in this initial
workflow. Embedded PDFs carry extra size and can create duplicates on reimport.

The setlist uses the shared project's order and numbers and represents missing
music explicitly. Keep reserve slots under the existing project semantics and
retain each approved part, score or edition as resolved in the pinned export.
Only the selected participant's assigned material belongs in that package.
Generate standard PDF metadata on export copies. The manifest retains stable
work, part or score role, edition and content identifiers, project order and
position, and exact snapshot, publication version and artifact hash. Keep the
archive's IDs authoritative. Use a collision-resistant filename per musical
identity whose name is independent of project order and mutable display titles.

Compare manifest versions to report unchanged, replaced and new files. Reuse an
unchanged filename without importing a second PDF. Offer explicit operator-led
overwrite only after checking unchanged pagination and layout, with a local
forScore backup and the prior archive export available. Use a version-specific
filename for a layout-changing revision. Record the new reference in the new
setlist and preserve prior exports. forScore's documented interfaces provide no
archive-UUID reconciliation or unattended annotation remapping for this workflow.
Scope any later prototype to local PDF, ZIP, manifest and documented XML output.

The delivered format uses standalone PDFs and XML filename references. Embedded
PDFs require forScore 14.3 or later and can create collision-adjusted filenames
on reimport. Keep the filename-reference ZIP for initial use and verify any
embedded-PDF convenience separately on a disposable device library.
Compatibility is conservative: identical pre-metadata PDF input and renderer
identity permit a compatible metadata-only replacement. Changes to the PDF
input use a version-specific filename even if a human might judge the layout
equivalent. The package comparison is advisory. Users choose whether to
overwrite a compatible file after backing up their library.

## Device acceptance scenarios

1. On a clean library, import two synthetic participant packages independently.
   Use different parts for a shared work, two works with the same title, a
   repeated item and a missing item. Verify exact manual setlist order,
   visible placeholders, proper editions and absence of the other participant's
   PDFs. Confirm that reserve numbering follows the source snapshot.
2. Read a full folder with front matter and mixed media. Verify that each PDF
   outline opens the intended page and that a CSV/TSV item bookmark spans the
   exact expected range. Fetch embedded metadata and check non-ASCII text and
   individual part versus conductor titles. Exercise CSV library import on a
   disposable library if that route is proposed for delivery.
3. Reimport a manifest and referenced setlist with the PDFs already present.
   Check for duplicate scores and setlists and document the app's prompt and
   result. Test an absent referenced file and a file renamed in forScore. On
   14.3 or later, test embedded-PDF collisions separately before offering them.
4. Add editable markings and a bookmark to an existing score. Import a
   same-layout revision using explicit overwrite. Verify the annotations,
   metadata, setlist links and bookmark placement. Deliver a reordered revision
   under a new filename and verify the prior annotated version remains playable.
5. On an iPad with WAN blocked and no cloud provider configured, extract and
   import the package from an authenticated LAN download and from local storage.
   Disconnect from the LAN and verify both folder reading and setlist navigation.
   Record exact iPadOS and forScore versions and actual selection, reimport and
   update behavior before claiming device compatibility.
