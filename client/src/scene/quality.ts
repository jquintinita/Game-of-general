/** Low-quality mode: touch devices or `?lq` in the URL. Disables shadows, environment lighting and extra effects. */
export const LOW_QUALITY: boolean =
  typeof window !== 'undefined' &&
  (window.matchMedia?.('(pointer: coarse)').matches || new URLSearchParams(window.location.search).has('lq'));
