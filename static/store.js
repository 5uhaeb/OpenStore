"use strict";
const byId = id => document.getElementById(id);
function node(tag, text, className) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = String(text);
  if (className) e.className = className;
  return e;
}
async function api(path, options = {}) {
  const r = await fetch(path, options);
  const v = await r.json();
  if (!r.ok) throw new Error(v.error || "Request failed.");
  return v;
}
byId("search-form").addEventListener("submit", async e => {
  e.preventDefault();
  const results = byId("results");
  results.replaceChildren();
  byId("search-message").textContent = "Searching GitHub…";
  try {
    const data = await api("/api/search?q=" + encodeURIComponent(byId("query").value.trim()));
    for (const repo of data.results) {
      const card = node("article", undefined, "repo");
      const h = node("h3", repo.repository);
      const d = node("p", repo.description || "No description provided.");
      const stars = node("span", "★ " + Number(repo.stars).toLocaleString(), "stars");
      const open = node("a", "View source ↗");
      open.href = repo.url;
      open.target = "_blank";
      open.rel = "noopener noreferrer";
      const test = node("button", "Inspect for APKs ↗");
      test.type = "button";
      test.addEventListener("click", () => {
        byId("url").value = repo.url;
        byId("forge").scrollIntoView({behavior:"smooth"});
        byId("inspect-form").requestSubmit();
      });
      card.append(h,d,stars,open,test);
      results.append(card);
    }
    byId("search-message").textContent = data.results.length + " repositories found. Source code is not automatically an Android app.";
  } catch(err) { byId("search-message").textContent = err.message; }
});
byId("inspect-form").addEventListener("submit", async e => {
  e.preventDefault();
  const content = byId("inspection");
  content.replaceChildren();
  byId("inspect-message").textContent = "Inspecting repository and source tree…";
  try {
    const url = byId("url").value.trim();
    const data = await api("/api/inspect", {method:"POST", headers:{"Content-Type":"application/json"},body:JSON.stringify({url})});
    const title = node("h3", data.repository);
    const desc = node("p", data.description);
    const license = node("span", "License: " + data.license, "pill");
    const source = node("span", "Commit: " + data.commit.slice(0,12), "pill");
    const android = node("span", "Android project: " + data.android.kind, "pill");
    const state = node("p", data.build_available
      ? "✓ Compatible Gradle source detected. A separate isolated builder could compile it."
      : "Not eligible for automatic building. Check Android project structure and redistribution license.",
      data.build_available ? "good" : "warn");
    const assets = node("div", undefined, "assets");
    for (const apk of data.releases) {
      const a = node("a", apk.name + " · " + apk.tag + " · upstream, unverified");
      a.href = apk.url; a.target = "_blank"; a.rel = "noopener noreferrer"; assets.append(a);
    }
    if (!data.releases.length) assets.append(node("p", "No published APK releases found."));
    const routesTitle = node("h4", "Available build routes");
    const routes = node("div", undefined, "assets");
    for (const route of (data.platform_routes || [])) {
      const line = node("p");
      line.append(node("strong", route.framework + " → " + route.targets.join(", ")),
                  node("span", " · " + route.readiness + " · " + route.note));
      routes.append(line);
    }
    content.append(title,desc,license,source,android,state,routesTitle,routes,node("p",data.warning),assets);
    byId("inspect-message").textContent = "Repository inspection complete. No code was executed.";
  } catch(err) {byId("inspect-message").textContent = err.message;}
});
