import { useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "./client.ts";

/** Query keys, kept in one place so invalidation can't drift. */
export const keys = {
  session: ["session"] as const,
  catalog: ["catalog"] as const,
  legal: ["legal"] as const,
  current: ["current"] as const,
  currentOptions: ["current", "options"] as const,
  currentTags: ["current", "tags"] as const,
  currentBadges: ["current", "badges"] as const,
  profiles: ["profiles"] as const,
  profile: (id: number) => ["profiles", id] as const,
  shareGroups: ["share-groups"] as const,
  servers: ["servers"] as const,
  server: (id: string) => ["servers", id] as const,
  account: ["account"] as const,
  analytics: (days: number) => ["analytics", days] as const,
};

export const useSession = () => useQuery({ queryKey: keys.session, queryFn: api.session });
export const useCatalog = () => useQuery({ queryKey: keys.catalog, queryFn: api.catalog, staleTime: Infinity });
export const useLegal = () => useQuery({ queryKey: keys.legal, queryFn: api.legal, staleTime: Infinity });

/** Refetch everything that depends on the live Discord profile or saved snapshots. */
export function useInvalidateProfiles() {
  const client = useQueryClient();
  return async () => {
    await Promise.all([
      client.invalidateQueries({ queryKey: keys.current }),
      client.invalidateQueries({ queryKey: keys.profiles }),
      client.invalidateQueries({ queryKey: keys.session }),
      client.invalidateQueries({ queryKey: keys.servers }),
    ]);
  };
}
