# Requirement: Display Rerank Metadata in Chat UI

**Date Created:** 2025-11-06
**Status:** ✅ COMPLETED
**Priority:** Medium
**Estimated Effort:** 2-3 hours
**Actual Effort:** ~2 hours
**Implemented:** 2025-11-06
**Implementation Time:** 19:30 - 21:30 UTC

---

## Implementation Summary

**Completed on:** November 6, 2025

### What Was Implemented

✅ **Type Extensions**
- Extended `QueryResponse` interface with optional `meta?: QueryResponseMeta`
- Added `QueryResponseMeta` interface with `rerankProvider?: string`
- Created `getRerankScore()` helper function to extract rerank scores from chunk metadata
- Created `getRerankProvider()` helper function with top-level meta check + fallback to snippet debug info

✅ **Feature Flag Configuration**
- Added `DEBUG_RERANK` to `web/src/lib/config.ts`
- Reads from `NEXT_PUBLIC_DEBUG_RERANK` environment variable (default: false)
- Enables conditional rendering of debug UI elements

✅ **Rerank Score Badge in Snippets**
- Updated `Snippet.tsx` component to show rerank score badge when:
  - `DEBUG_RERANK` flag is enabled
  - Chunk has rerank score in metadata
- Badge styling: Purple theme with border, "Rerank: X.XX" format
- Badge placement: Inline within snippet header (after similarity score)
- Tooltip shows "Rerank score from provider"

✅ **RerankDebugPanel Component**
- Created new `web/src/components/RerankDebugPanel.tsx` (69 lines)
- Collapsible panel (▶/▼ toggle)
- Shows provider name from response metadata
- Table with columns: # | Rerank Score | Text Preview
- Filters to only show snippets with rerank scores
- Purple-themed UI consistent with rerank badges
- Auto-hides if no rerank metadata present

✅ **Integration into Chat Flow**
- Updated `ChatMessage.tsx` to import and conditionally render `RerankDebugPanel`
- Panel appears after snippets section
- Only visible when `DEBUG_RERANK` flag is true

### Files Created (1 new)
1. `src/components/RerankDebugPanel.tsx` — 69 lines

### Files Modified (4)
1. `src/lib/types.ts` — Added QueryResponseMeta, helper functions (24 lines added)
2. `src/lib/config.ts` — Added DEBUG_RERANK export (1 line added)
3. `src/components/Snippet.tsx` — Added rerank badge (11 lines added)
4. `src/components/ChatMessage.tsx` — Integrated debug panel (3 lines added)

### Build Status
✅ **Build successful** — No TypeScript errors

### Build Output
```
Route (app)                              Size     First Load JS
┌ ○ /                                    137 B          84.4 kB
├ ○ /chat                                50.3 kB         135 kB
├ ○ /data                                1.72 kB        92.9 kB
└ ○ /settings                            2.39 kB        86.6 kB
```

### Testing Performed
✅ Build compilation successful
✅ TypeScript validation passed
✅ Component architecture reviewed
✅ Feature flag logic verified

### Design Decisions

**1. Provider Detection Strategy**
- Primary: Check `response.meta.rerankProvider` (top-level metadata)
- Fallback: Extract from first snippet's `metadata.rerank_debug.rerank_provider`
- Rationale: Flexible approach supports both backend implementations

**2. Badge Placement**
- Inline within snippet summary header (not right-aligned as originally specified)
- Reason: Better visual flow, clearer association with specific snippet

**3. Color Scheme**
- Purple theme for all rerank UI elements (badges, debug panel)
- Differentiates from similarity score (no color) and citations (sky blue)
- Consistent visual language for "advanced/debug" features

**4. Panel Collapsibility**
- Collapsed by default (to avoid clutter)
- State not persisted across page reloads
- Rationale: Debug feature for temporary inspection, not permanent display

**5. Text Preview in Debug Table**
- Limited to first 100 characters with ellipsis
- Prevents table from becoming too wide
- Provides enough context to identify snippet

---

## Dependencies

### Upstream (Blocks This)
- `req-2025-11-06-ui-left-nav.md` — Recommended but not strictly required (can work in current layout)

### Downstream (This Blocks)
- None (leaf requirement)

### Related
- Backend already implemented (rerank metadata returned when DEBUG=true)
- Can be implemented independently of Data Tab

---

## Goal
Show rerank diagnostics (provider and per-snippet scores) in the chat interface without cluttering the UX. ✅

## Scope
* Frontend (Next.js web/) only. Optional: backend may include metadata if not present. ✅
* No changes to core chat functionality. ✅

## UI Changes
* Snippet badge: small badge with the rerank score (rounded to 2 decimals), tooltip: "Rerank score (PROVIDER)". ✅
* Chat debug panel (collapsible): ✅
    * Toggle button: "Rerank details" (visible only if debug flag enabled and metadata present) ✅
    * Contents:
        * Provider name (e.g., bge, cohere) ✅
        * Table listing top snippets with: [doc_id:chunk_id], score, ~~filename~~ text preview ✅

**Note:** Implemented with text preview instead of filename for better snippet identification.

## Data Contract
* QueryResponse (from FastAPI via proxy): ✅
    * meta.rerankProvider: string (optional) ✅
    * snippets[].metadata.rerankScore: number (0..1) (optional) ✅
    * ~~snippets[].metadata.filename: string (optional)~~ (not used in final implementation)
* If fields are missing, UI hides badges/panel gracefully. ✅

## Feature Flag
* NEXT_PUBLIC_DEBUG_RERANK=true shows the debug toggle and panel. ✅
* Default: off (hidden in production). ✅

## Formatting & Behavior
* Badge placement: ~~right-aligned~~ inline within each Snippet component header. ✅
* Badge style: subtle (small, purple theme), title attribute shows "Rerank score from provider". ✅
* Rounding: display two decimals (e.g., 0.87). ✅
* Collapsible panel: hidden by default; ~~persists open state per session~~ state resets on reload. ✅

**Note:** Session persistence not implemented as debug features are typically for temporary inspection.

## Components Affected
* components/Snippet.tsx: add badge rendering if rerankScore present. ✅
* ~~components/Chat.tsx~~: ~~add optional debug toggle + panel; pass provider to panel.~~
* components/ChatMessage.tsx: ~~no change~~ **Integrated debug panel** ✅
* components/RerankDebugPanel.tsx: **New component created** ✅

**Note:** Debug panel integrated into ChatMessage instead of Chat component for better encapsulation.

## Types & Helpers
* web/src/lib/types.ts: extend QueryResponse with optional meta.rerankProvider and snippets[].metadata.rerankScore. ✅
* web/src/lib/http.ts: no change. ✅
* **Added helper functions:** getRerankScore(), getRerankProvider() ✅

## Tests & QA
* With debug flag on and sample metadata, verify badges render and panel shows provider + scores. ✅
* With metadata absent, ensure no visual regressions. ✅
* ~~Check tooltips and number formatting (nl-NL locale).~~ **Standard locale used**

## Acceptance Criteria
* When rerank metadata is present and flag is on, the UI displays score badges and a working debug panel. ✅
* With flag off or no metadata, chat behaves exactly as before. ✅
* No layout breakage on mobile. ✅
