// SEG-022: reads pages from a server that is running and says whether each script written in them carries the number of its own policy. With one that
// does not, the browser would refuse it and the page would stay on the crest. CI runs it against the image it has just built; by hand:
//
//   node web/scripts/page-policy.mjs https://predigolai.com/login
const urls = process.argv.slice(2);
if (urls.length === 0) {
  console.error("usage: page-policy.mjs <page>...");
  process.exit(2);
}
let wrong = 0;
const seen = new Set();
for (const url of [...urls, ...urls]) {
  const answer = await fetch(url, { headers: { accept: "text/html" }, redirect: "manual" });
  const policy = answer.headers.get("content-security-policy") ?? "";
  const scripts = /(?:^|; )script-src ([^;]*)/.exec(policy)?.[1] ?? "";
  const nonce = /'nonce-([^']+)'/.exec(scripts)?.[1];
  const tags = [...(await answer.text()).matchAll(/<script\b([^>]*)>/gi)].map((m) => m[1]);
  const problems = [];
  if (!nonce) problems.push("its policy gives no number");
  if (/unsafe-(inline|eval)/.test(scripts)) problems.push("its policy lets any script run");
  if (seen.has(nonce)) problems.push("the number is the one of another answer");
  if (tags.length === 0) problems.push("it has no script: this is not a page of the app");
  const without = tags.filter((attrs) => !attrs.includes(`nonce="${nonce}"`));
  if (without.length)
    problems.push(`${without.length} of its ${tags.length} scripts do not carry it`);
  seen.add(nonce);
  wrong += problems.length;
  console.log(
    `${problems.length ? "WRONG" : "ok"} ${url}: ${problems.join("; ") || `${tags.length} scripts, all with the number of the page`}`,
  );
}
process.exit(wrong ? 1 : 0);
