/** Stands in for a page's data until it arrives, and says when it can't. */
export function Loading({ failed }: Readonly<{ failed: boolean }>) {
  return failed ? (
    <p className="alert" role="alert">
      The claims system is not responding. This page will keep trying.
    </p>
  ) : (
    <p>Loading</p>
  );
}
