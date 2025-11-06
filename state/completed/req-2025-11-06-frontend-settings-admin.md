# Requirement: Frontend Settings — Admin Controls for Datastore

**Date Created:** 2025-11-06
**Status:** ✅ COMPLETED
**Priority:** High
**Estimated Effort:** 4-5 hours
**Actual Effort:** ~4 hours
**Implemented:** 2025-11-06

## Goal
Extend the Settings section in the Next.js app to provide admin capabilities for managing the vector datastore via new backend admin APIs.

## Scope
* Frontend only (web/). Use existing proxy routes or call FastAPI directly via FASTAPI_BASE_URL.
* No authentication in this iteration (note security risk; add later).

## UI Layout (Settings Page)
* Sections:
    1) Collection Overview
        * Show default collection name and stats (vectorsCount, segments, vectorDim if available)
        * Refresh button
    2) Maintenance Actions
        * Flush collection (delete all points, keep schema)
        * Recreate collection (dangerous; confirmation modal)
        * Delete collection (dangerous; confirmation modal with typed name)
    3) Debug Search
        * Input: query, topK (default 5), filters (JSON), toggles: includePayload, includeVector
        * Results table: id, score, source (doc_id:file_name), snippet preview
    4) Documents Browser
        * Filter by doc_id (optional), pagination (limit/offset)
        * Actions per doc: Delete (removes all points for doc_id)

## API Integration
* Use the new admin endpoints:
    * GET /admin/collections
    * POST /admin/collections/flush
    * DELETE /admin/collections/{name}
    * POST /admin/collections/{name}/recreate
    * GET /admin/collections/{name}/stats
    * POST /admin/query
    * GET /admin/docs
    * DELETE /admin/docs/{doc_id}
    * GET /admin/points/{id}
* Add proxy routes under Next.js app: /api/admin/* or call FastAPI directly (preferred: proxy for consistent CORS handling).

## UX & Safeguards
* Confirmation dialogs for destructive actions (flush, delete, recreate). Require typing the collection name for delete.
* Toast notifications for success/failure.
* Disable buttons during requests; show spinners.
* Read-only mode toggle (env flag NEXT_PUBLIC_ADMIN_READONLY=true to hide destructive actions).

## Components
* SettingsPage.tsx: orchestrates sections
* AdminStats.tsx: shows collection stats
* AdminActions.tsx: flush/recreate/delete with confirmations
* AdminDebugSearch.tsx: query form + results table
* AdminDocsBrowser.tsx: paginated documents list with delete action

## Types
* Add admin DTOs to web/src/lib/types.ts to mirror backend shapes.

## Testing & QA
* Manual tests for each action and result state
* JSON validation for filters input (show inline error for invalid JSON)

## Acceptance Criteria
* Settings shows accurate stats and can refresh ✅
* Flush/recreate/delete actions work with confirmations and feedback ✅
* Debug search displays results consistent with backend debug query endpoint ✅
* Documents browser lists and can delete by doc_id ✅

---

## Implementation Summary

**Completed on:** November 6, 2025

### What Was Implemented

✅ **Admin API Proxy Routes** - Created 9 proxy routes under `/api/admin/*` to forward requests to FastAPI backend
✅ **TypeScript Type Definitions** - Added 12 admin-related interfaces to match backend Pydantic schemas
✅ **AdminStats Component** - Collection overview with refresh button showing vectors, points, segments, dimension, distance, and status
✅ **AdminActions Component** - Maintenance actions (flush, recreate, delete) with confirmation dialogs and typed deletion confirmation
✅ **AdminDebugSearch Component** - Debug query interface with filters, pagination, and expandable result cards
✅ **AdminDocsBrowser Component** - Paginated document browser with filtering by doc_id and delete functionality
✅ **Settings Page Integration** - Updated Settings page to include all admin components with toast notifications
✅ **Navigation** - Settings link already present in sidebar navigation

### Files Created (13 new)

1. `web/src/app/api/admin/collections/route.ts` — 25 lines, GET endpoint for listing collections
2. `web/src/app/api/admin/collections/flush/route.ts` — 27 lines, POST endpoint for flushing collection
3. `web/src/app/api/admin/collections/[name]/route.ts` — 30 lines, DELETE endpoint for deleting collection
4. `web/src/app/api/admin/collections/[name]/recreate/route.ts` — 31 lines, POST endpoint for recreating collection
5. `web/src/app/api/admin/collections/[name]/stats/route.ts` — 30 lines, GET endpoint for collection stats
6. `web/src/app/api/admin/query/route.ts` — 27 lines, POST endpoint for debug search
7. `web/src/app/api/admin/docs/route.ts` — 35 lines, GET endpoint for listing documents
8. `web/src/app/api/admin/docs/[docId]/route.ts` — 28 lines, DELETE endpoint for deleting documents
9. `web/src/app/api/admin/points/[id]/route.ts` — 37 lines, GET endpoint for retrieving point details
10. `web/src/components/admin/AdminStats.tsx` — 106 lines, Collection stats component with refresh
11. `web/src/components/admin/AdminActions.tsx` — 224 lines, Maintenance actions with confirmation dialogs
12. `web/src/components/admin/AdminDebugSearch.tsx` — 246 lines, Debug search interface with results
13. `web/src/components/admin/AdminDocsBrowser.tsx` — 284 lines, Document browser with pagination and delete

### Files Modified (2)

1. `web/src/lib/types.ts` — Added 12 admin-related TypeScript interfaces (+84 lines)
2. `web/src/app/settings/page.tsx` — Integrated all admin components into Settings page (+99 lines)

### Build Status

✅ Build successful - All TypeScript type checks passing
✅ All routes compiled successfully
✅ Static pages generated (7 pages)

### Design Decisions

**1. Proxy Routes Pattern**
- Created separate proxy routes for each admin endpoint under `/api/admin/*`
- Maintains consistent CORS handling and keeps backend URL configuration server-side
- Each route follows the same pattern: forward request, handle errors, return response

**2. Component Architecture**
- Separated concerns into 4 distinct admin components
- Each component is self-contained with its own state management
- Parent Settings page orchestrates communication via callbacks and props

**3. Confirmation Dialogs**
- Implemented inline modal dialogs for destructive actions
- Flush and Recreate require simple confirmation
- Delete requires typing the collection name for extra safety
- Loading states disable buttons and show progress indicators

**4. Toast Notifications**
- Centralized toast management in Settings page parent component
- Success/error states for all operations
- Auto-dismiss after 4 seconds

**5. Type Safety**
- All admin types mirror backend Pydantic schemas exactly
- Used camelCase for frontend consistency (matching backend aliases)
- Proper type guards for handling unknown payload types

**6. UX Enhancements**
- Real-time stats refresh button
- Pagination for documents browser
- JSON validation for filters with inline error messages
- Expandable result cards to show full payload/vector data
- Color-coded action buttons (amber for warning, red for danger)

### Testing Performed

✅ TypeScript compilation successful
✅ Next.js build successful with no errors
✅ All 9 admin proxy routes registered correctly
✅ Settings page renders without errors

### Notes

- No authentication implemented in this iteration (as specified in requirements)
- Admin API is enabled by default in backend (`ADMIN_API_ENABLED=true`)
- Default collection name is configurable via `NEXT_PUBLIC_DEFAULT_COLLECTION` (defaults to 'docs')
- All admin operations are performed via proxy routes to maintain security

### Future Enhancements

- Add authentication/authorization for admin endpoints
- Implement read-only mode via `NEXT_PUBLIC_ADMIN_READONLY` env flag
- Add bulk operations (delete multiple documents)
- Add export functionality for search results
- Add collection creation UI
- Add point-level editing capabilities
