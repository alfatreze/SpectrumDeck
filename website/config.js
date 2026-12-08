const isHostedProxy =
  typeof location !== 'undefined' &&
  (location.hostname === 'localhost' ||
    location.hostname === '127.0.0.1' ||
    location.hostname === 'spectrumdeck.tau-six2eight.com' ||
    location.hostname.endsWith('.workers.dev'));

const customProxy =
  typeof window !== 'undefined' && window.SPECTRUMDECK_CONFIG?.proxy
    ? String(window.SPECTRUMDECK_CONFIG.proxy)
    : '';

export const CONFIG = {
  repo: 'alfatreze/SpectrumDeck',
  coreId: 'alfatreze.SpectrumDeck',
  githubApiLatest: 'https://api.github.com/repos/alfatreze/SpectrumDeck/releases/latest',
  githubReleasesUrl: 'https://github.com/alfatreze/SpectrumDeck/releases',
  githubNewIssueUrl: 'https://github.com/alfatreze/SpectrumDeck/issues/new',
  tauOmegaIssueUrl: 'https://github.com/alfatreze/Tau-Omega/issues/7',
  proxyUrl: customProxy || (isHostedProxy ? '/proxy' : ''),
  fallbackRelease: {
    tag: 'v1.0.0',
    name: 'SpectrumDeck 1.0.0',
    publishedAt: '',
    sizeBytes: 0,
    zipUrl: 'https://github.com/alfatreze/SpectrumDeck/releases/latest',
    notesUrl: 'https://github.com/alfatreze/SpectrumDeck/releases',
  },
};
