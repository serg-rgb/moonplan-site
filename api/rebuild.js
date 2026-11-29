/**
 * Daily rebuild so the UTC "Moon today" table stays current.
 * Vercel Cron calls GET /api/rebuild. Set DEPLOY_HOOK_URL to a deploy hook
 * for this project. If CRON_SECRET is set, a manual call must send
 * Authorization: Bearer <CRON_SECRET>. The hook URL is never written to the response.
 */
module.exports = async function handler(req, res) {
  const fromCron = req.headers['x-vercel-cron'] === '1';
  const secret = process.env.CRON_SECRET;
  const bearer = secret && req.headers.authorization === `Bearer ${secret}`;
  if (!fromCron && !bearer) {
    res.status(401).json({ ok: false });
    return;
  }
  const hook = process.env.DEPLOY_HOOK_URL;
  if (!hook) {
    res.status(200).json({ ok: false, reason: 'DEPLOY_HOOK_URL is not set' });
    return;
  }
  const response = await fetch(hook, { method: 'POST' });
  res.status(200).json({ ok: response.ok, status: response.status });
};
