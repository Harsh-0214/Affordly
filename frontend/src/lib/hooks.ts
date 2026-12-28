import { useState } from "react";
import useSWR, { type SWRResponse, useSWRConfig } from "swr";
import { api, type ApiError, messageFrom } from "./api";
import { clearColour, takeOldColour } from "./theme";

export function useApi<T>(path: string | null): SWRResponse<T, ApiError> {
  return useSWR<T, ApiError>(path, (key: string) => api<T>(key), {
    shouldRetryOnError: false,
    revalidateOnFocus: false,
    keepPreviousData: true,
  });
}

/** Most numbers depend on each other, so after any change we refresh everything on screen. */
export function useRefresh(): () => Promise<unknown> {
  const { mutate } = useSWRConfig();
  return () => mutate(() => true);
}

/** Forget everything about the last person, for example when someone else signs in here. */
export function useForget(): () => Promise<unknown> {
  const { mutate } = useSWRConfig();
  return () => {
    takeOldColour();
    clearColour();
    return mutate(() => true, undefined, { revalidate: false });
  };
}

/** Run a change, refresh the numbers, and keep the busy and error states for the form. */
export function useAction() {
  const refresh = useRefresh();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function run(change: () => Promise<unknown>): Promise<boolean> {
    setBusy(true);
    setError(undefined);
    try {
      await change();
      await refresh();
      return true;
    } catch (caught) {
      setError(messageFrom(caught));
      return false;
    } finally {
      setBusy(false);
    }
  }
  return { run, busy, error };
}
