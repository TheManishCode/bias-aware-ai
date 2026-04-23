import { NextResponse } from "next/server";

const AUDIT_URL =
  process.env.BACKEND_URL?.replace("/analyze", "/audit") ??
  "http://localhost:8000/audit";

export async function GET() {
  try {
    const response = await fetch(AUDIT_URL, { cache: "no-store" });
    if (!response.ok) {
      return NextResponse.json(
        { error: "Audit endpoint unavailable" },
        { status: response.status }
      );
    }
    const data = await response.json();
    return NextResponse.json(data, { status: 200 });
  } catch {
    return NextResponse.json(
      { error: "Could not reach backend audit endpoint." },
      { status: 502 }
    );
  }
}
