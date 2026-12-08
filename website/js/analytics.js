export function trackEvent(name, data) {
  try {
    if (typeof window !== 'undefined' && typeof window.umami?.track === 'function') {
      if (data && typeof data === 'object') {
        window.umami.track(name, data);
      } else {
        window.umami.track(name);
      }
    }
  } catch {
    // Analytics must never interrupt user flows.
  }
}
