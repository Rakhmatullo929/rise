import { connection } from "next/server";

/** Связь rise.luxury с iOS-приложением: ссылки на товар и заказ открываются в приложении. */
export async function GET() {
  await connection();
  const team = process.env.APPLE_TEAM_ID;
  const apps = team ? [`${team}.luxury.rise.app`] : [];
  return Response.json({
    applinks: {
      details: [{ appIDs: apps, components: [{ "/": "/*/product/*" }, { "/": "/*/orders/*" }] }],
    },
    webcredentials: { apps },
  });
}
