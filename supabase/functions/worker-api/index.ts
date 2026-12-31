import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, "Content-Type": "application/json" },
  });

const hex = (bytes: Uint8Array) =>
  Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");

async function sha256(value: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return hex(new Uint8Array(digest));
}

function randomToken(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  return hex(bytes);
}

const supabaseUrl = Deno.env.get("SUPABASE_URL");
const serviceRoleKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  if (!supabaseUrl || !serviceRoleKey) return json({ error: "Server configuration missing" }, 500);

  const db = createClient(supabaseUrl, serviceRoleKey, {
    auth: { persistSession: false, autoRefreshToken: false },
  });

  const url = new URL(req.url);
  const route = url.pathname.split("/").filter(Boolean).pop();

  try {
    const body = await req.json();

    if (route === "pair") {
      const workerId = String(body.worker_id ?? "");
      const pairingCode = String(body.pairing_code ?? "");
      if (!workerId || !/^[a-f0-9]{64}$/i.test(pairingCode)) {
        return json({ error: "worker_id and a valid pairing_code are required" }, 400);
      }

      const { data: worker, error } = await db
        .from("worker_connections")
        .select("id, worker_type, credential_hash, credential_expires_at")
        .eq("id", workerId)
        .eq("worker_type", "colab")
        .maybeSingle();

      if (error) return json({ error: "Could not verify pairing" }, 500);
      if (!worker?.credential_hash || !worker.credential_expires_at) {
        return json({ error: "Pairing code is invalid or expired" }, 401);
      }
      if (new Date(worker.credential_expires_at).getTime() <= Date.now()) {
        return json({ error: "Pairing code is invalid or expired" }, 401);
      }
      if ((await sha256(pairingCode)) !== worker.credential_hash) {
        return json({ error: "Pairing code is invalid or expired" }, 401);
      }

      const workerToken = randomToken();
      const tokenHash = await sha256(workerToken);
      const { error: updateError } = await db
        .from("worker_connections")
        .update({
          credential_hash: tokenHash,
          credential_expires_at: null,
          status: "connected",
          last_heartbeat: new Date().toISOString(),
        })
        .eq("id", workerId)
        .eq("credential_hash", worker.credential_hash);

      if (updateError) return json({ error: "Could not complete pairing" }, 500);

      return json({ worker_id: workerId, worker_token: workerToken, message: "Paired. Store this token only in the active Colab runtime." });
    }

    if (route === "heartbeat") {
      const auth = req.headers.get("Authorization") ?? "";
      const token = auth.startsWith("Bearer ") ? auth.slice(7) : "";
      if (!/^[a-f0-9]{64}$/i.test(token)) return json({ error: "Unauthorized" }, 401);

      const tokenHash = await sha256(token);
      const { data: worker, error } = await db
        .from("worker_connections")
        .select("id, worker_type")
        .eq("credential_hash", tokenHash)
        .eq("worker_type", "colab")
        .maybeSingle();

      if (error) return json({ error: "Could not authenticate worker" }, 500);
      if (!worker) return json({ error: "Unauthorized" }, 401);

      const { error: updateError } = await db
        .from("worker_connections")
        .update({ status: "connected", last_heartbeat: new Date().toISOString() })
        .eq("id", worker.id);

      if (updateError) return json({ error: "Heartbeat update failed" }, 500);
      return json({ ok: true, worker_id: worker.id, server_time: new Date().toISOString() });
    }

    if (route === "claim" || route === "progress" || route === "complete" || route === "fail") {
      return json({
        error: "Queue execution is not enabled yet.",
        reason: "The live jobs schema and safe-job RPC contracts must be verified before enabling mutations.",
      }, 501);
    }

    return json({ error: "Unknown endpoint" }, 404);
  } catch {
    return json({ error: "Invalid request" }, 400);
  }
});
