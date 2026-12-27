import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { actionError, ApiError, type Session } from "./api";
import { endSession, sessionKey, workspaceOptions, workspacesOptions } from "./queries";

export function useAction(actorId?: string, workspaceId?: string) {
  const client = useQueryClient();
  const running = useRef(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function run(action: () => Promise<void>, confirmedMessage = "") {
    if (running.current) return;
    running.current = true;
    setPending(true);
    setError("");
    setSuccess("");
    try {
      await action();
      setSuccess(confirmedMessage);
    } catch (failure) {
      if (
        actorId &&
        client.getQueryData<Session>(sessionKey)?.id === actorId &&
        failure instanceof ApiError
      ) {
        if (failure.status === 401) endSession(client, true);
        if (
          workspaceId &&
          (failure.status === 403 || failure.status === 404) &&
          failure.code !== "CSRF_REJECTED"
        ) {
          void client.invalidateQueries({
            queryKey: workspaceOptions(actorId, workspaceId).queryKey,
          });
          void client.invalidateQueries({ queryKey: workspacesOptions(actorId).queryKey });
        }
      }
      setError(actionError(failure));
    } finally {
      running.current = false;
      setPending(false);
    }
  }

  return { run, pending, error, success };
}
