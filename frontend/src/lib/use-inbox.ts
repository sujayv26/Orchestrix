import { useQuery } from "@tanstack/react-query";
import { apiRead, ApiError, id, object, name, list } from "./api";
export function useInbox(actor: string) {
  return useQuery({
    queryKey: ["authorized", actor, "beta-inbox"],
    retry: false,
    queryFn: async ({ signal }) => {
      try {
        return await apiRead(
          "/beta/inbox",
          (v) => {
            const data = object(v);
            return {
              google: data.google === true,
              confirmed: typeof data.confirmed === "string" ? data.confirmed : null,
              platform: data.platform === true,
              invites: list(data.invites, (entry) => {
                const i = object(entry);
                return { id: id(i.id), name: name(i.name), role: name(i.role) };
              }),
            };
          },
          signal,
        );
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return null;
        throw e;
      }
    },
  });
}
