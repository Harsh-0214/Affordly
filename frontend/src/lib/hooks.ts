import useSWR, { type SWRResponse, useSWRConfig } from "swr";
import { api, type ApiError } from "./api";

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

/** Forget everything held in memory, for example when someone else signs in on this device. */
export function useForget(): () => Promise<unknown> {
  const { mutate } = useSWRConfig();
  return () => mutate(() => true, undefined, { revalidate: false });
}
