/** Server-side fetch client. Keep credentials outside browsers and prompts. */
export async function callDuckGuard(
  origin: string,
  token: string,
  action: string,
  args: Record<string, string | boolean | number>,
): Promise<{ status: number; result: unknown }> {
  if (
    !/^(https:\/\/[a-zA-Z0-9.-]+(:\d{1,5})?|http:\/\/127\.0\.0\.1:\d{1,5})$/.test(
      origin,
    ) ||
    !/^[a-zA-Z][a-zA-Z0-9_.-]{0,63}$/.test(action)
  ) {
    throw new Error("Invalid gateway origin or action");
  }
  const res = await fetch(origin + "/v1/actions/" + action, {
    method: "POST",
    headers: {
      "content-type": "application/json",
      authorization: "Bearer " + token,
    },
    body: JSON.stringify(args),
    signal: AbortSignal.timeout(55000),
    redirect: "error",
    credentials: "omit",
  });
  return { status: res.status, result: await res.json() };
}
