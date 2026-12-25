// The site used to live under /GrabLine/. Send old links to the same place at the root.
if (/^\/GrabLine(\/|$)/i.test(location.pathname)) {
  const path = location.pathname.replace(/^\/GrabLine\/*/i, "/");
  location.replace(location.origin + path + location.search + location.hash);
}
