import { FASTAPI_BASE_URL } from "@/lib/config";
import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

interface RouteParams {
  params: {
    docId: string;
  };
}

// DELETE /api/admin/docs/[docId] - Delete all points for a document
export async function DELETE(request: NextRequest, { params }: RouteParams) {
  try {
    const { docId } = params;
    const upstream = await fetch(`${FASTAPI_BASE_URL}/admin/docs/${encodeURIComponent(docId)}`, {
      method: "DELETE",
      headers: { "Content-Type": "application/json" },
    });
    const data = await upstream.text();
    const contentType = upstream.headers.get("content-type") ?? "application/json";
    return new NextResponse(data, {
      status: upstream.status,
      headers: { "content-type": contentType },
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Failed to reach backend";
    return NextResponse.json({ detail: message }, { status: 502 });
  }
}
