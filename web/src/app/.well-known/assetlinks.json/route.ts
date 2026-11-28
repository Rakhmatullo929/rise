import { connection } from "next/server";

/** Связь rise.luxury с Android-приложением (Digital Asset Links). */
export async function GET() {
  await connection();
  const fingerprints = (process.env.ANDROID_CERT_SHA256 ?? "").split(",").filter(Boolean);
  return Response.json([
    {
      relation: ["delegate_permission/common.handle_all_urls"],
      target: { namespace: "android_app", package_name: "luxury.rise.app", sha256_cert_fingerprints: fingerprints },
    },
  ]);
}
