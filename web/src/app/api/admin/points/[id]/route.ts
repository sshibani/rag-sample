import { FASTAPI_BASE_URL } from "@/lib/config";
import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

interface RouteParams {
  params: {
    id: string;
  };
}

// GET /api/admin/points/[id] - Get a single point by ID
export async function GET(request: NextRequest, { params }: RouteParams) {
  try {
    const { id } = params;
    const url = new URL(request.url);
    const withVectors = url.searchParams.get("withVectors") === "true";

    const queryParams = new URLSearchParams();
    if (withVectors) {
      queryParams.append("withVectors", "true");
    }

    const queryString = queryParams.toString();
    const fetchUrl = `${FASTAPI_BASE_URL}/admin/points/${encodeURIComponent(id)}${queryString ? `?${queryString}` : ""}`;

    const upstream = await fetch(fetchUrl, {
      method: "GET",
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
