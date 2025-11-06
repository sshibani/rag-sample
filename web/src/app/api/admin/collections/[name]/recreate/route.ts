import { FASTAPI_BASE_URL } from "@/lib/config";
import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

interface RouteParams {
  params: {
    name: string;
  };
}

// POST /api/admin/collections/[name]/recreate - Recreate a collection
export async function POST(request: NextRequest, { params }: RouteParams) {
  try {
    const { name } = params;
    const upstream = await fetch(`${FASTAPI_BASE_URL}/admin/collections/${encodeURIComponent(name)}/recreate`, {
      method: "POST",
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
