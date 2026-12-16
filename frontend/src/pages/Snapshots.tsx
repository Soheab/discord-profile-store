import { SaveIcon } from "@discord-mana/icons";
import { Button, InlineNotice, Stack, Text, TextInput } from "@discord-mana/components";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router";

import { api, errorMessage } from "../api/client.ts";
import { keys, useCatalog, useInvalidateProfiles, useSession } from "../api/hooks.ts";
import type { ApplyResult, SnapshotView } from "../api/schema.ts";
import { ProfileCard } from "../components/ProfileCard.tsx";
import { ErrorNotice, LinkButton, Loading, Page, Section, formatDate } from "../components/ui.tsx";

export function SnapshotsPage() {
  const session = useSession();
  const catalog = useCatalog();
  const navigate = useNavigate();
  const invalidate = useInvalidateProfiles();
  const connected = session.data?.discord_connected === true;
  const profiles = useQuery({ queryKey: keys.profiles, queryFn: api.profiles });
  const [name, setName] = useState("");

  const saveCurrent = useMutation({
    mutationFn: () => api.saveCurrent(name.trim()),
    onSuccess: async (created) => {
      setName("");
      await invalidate();
      await navigate(`/profiles/${created.id}`);
    },
  });

  const maxGlobal = catalog.data?.max_global_profiles;

  return (
    <Page
      title="Saved profiles"
      actions={<LinkButton to="/profiles/import" text="Import share file" />}
    >
      {connected && (
        <Section
          title="Save current Discord profile"
          description={
            maxGlobal === undefined
              ? "Capture your live Discord profile as a snapshot you can restore later."
              : `Capture your live Discord profile as a snapshot (${profiles.data?.length ?? 0} of ${maxGlobal}).`
          }
        >
          <form
            className="inline-form"
            onSubmit={(event) => {
              event.preventDefault();
              if (name.trim() !== "") {
                saveCurrent.mutate();
              }
            }}
          >
            <TextInput
              label="Snapshot name"
              placeholder="e.g. Main profile"
              maxLength={100}
              value={name}
              onChange={setName}
            />
            <Button
              type="submit"
              icon={SaveIcon} text="Save snapshot"
              disabled={name.trim() === ""}
              loading={saveCurrent.isPending}
            />
          </form>
          {saveCurrent.isError && <InlineNotice type="critical" message={errorMessage(saveCurrent.error)} />}
        </Section>
      )}

      {profiles.isPending ? (
        <Loading />
      ) : profiles.isError ? (
        <ErrorNotice error={profiles.error} onRetry={() => void profiles.refetch()} />
      ) : profiles.data.length === 0 ? (
        <InlineNotice
          type="info"
          message="You haven't saved any profiles yet. Save your live profile above or import a share file."
        />
      ) : (
        <div className="card-grid">
          {profiles.data.map((snapshot) => (
            <SnapshotCard key={snapshot.id} snapshot={snapshot} connected={connected} />
          ))}
        </div>
      )}
    </Page>
  );
}

function SnapshotCard({ snapshot, connected }: { snapshot: SnapshotView; connected: boolean }) {
  const invalidate = useInvalidateProfiles();
  const [result, setResult] = useState<ApplyResult | null>(null);
  const [excluded, setExcluded] = useState<string[]>([]);
  const [saveCurrentAs, setSaveCurrentAs] = useState("Before apply");

  const apply = useMutation({
    mutationFn: (input: { force?: boolean; save_current_as?: string | null; exclude?: string[] }) =>
      api.applyProfile(snapshot.id, input),
    onSuccess: async (data) => {
      setResult(data);
      if (data.applied) {
        setExcluded([]);
        await invalidate();
      }
    },
  });

  const retryExcluding = (fields: string[]) => {
    const next = [...new Set([...excluded, ...fields])];
    setExcluded(next);
    apply.mutate({ force: true, exclude: next });
  };

  return (
    <div className={snapshot.is_applied ? "snapshot-card snapshot-card-applied" : "snapshot-card"}>
      <div className="snapshot-card-header">
        <Link to={`/profiles/${snapshot.id}`}>
          <Text variant="heading-md/semibold">{snapshot.name}</Text>
        </Link>
        {snapshot.is_applied && <span className="tag-pill">Applied</span>}
      </div>
      <ProfileCard look={snapshot.look} title={snapshot.name} />
      <div className="snapshot-card-footer">
        <Text variant="body-xs/normal" color="text-muted">
          Updated {formatDate(snapshot.updated_at)}
        </Text>
        <Stack direction="horizontal" gap={8} wrap>
          {connected && (
            <Button
              variant={snapshot.is_applied ? "secondary" : "primary"}
              size="sm"
              text={snapshot.is_applied ? "Re-apply" : "Apply"}
              loading={apply.isPending}
              onClick={() => {
                setExcluded([]);
                apply.mutate({ force: false });
              }}
            />
          )}
          <LinkButton to={`/profiles/${snapshot.id}`} text="Open" />
        </Stack>
      </div>

      {apply.isError && <InlineNotice type="critical" message={errorMessage(apply.error)} />}

      {result !== null && result.failed_fields.length > 0 && (
        <InlineNotice
          type="warning"
          title="Discord rejected part of this profile"
          message={
            <Stack gap={8}>
              {result.failed_fields.map((item) => (
                <Text key={item.field} variant="body-xs/normal">
                  <strong>{item.label}:</strong> {item.message}
                </Text>
              ))}
              <div>
                <Button
                  size="xs"
                  text={`Apply without ${result.failed_fields.map((f) => f.label).join(", ")}`}
                  loading={apply.isPending}
                  onClick={() => retryExcluding(result.failed_fields.map((f) => f.field))}
                />
              </div>
            </Stack>
          }
        />
      )}

      {result?.needs_confirmation === true && (
        <InlineNotice
          type="warning"
          title="Current live profile isn't saved"
          message={
            <Stack gap={8}>
              <Text variant="body-xs/normal">
                Save your current profile first, or overwrite it without saving.
              </Text>
              <TextInput
                label="Save current profile as"
                maxLength={100}
                value={saveCurrentAs}
                onChange={setSaveCurrentAs}
              />
              <Stack direction="horizontal" gap={8} wrap>
                <Button
                  size="xs"
                  text="Save & apply"
                  disabled={saveCurrentAs.trim() === ""}
                  loading={apply.isPending}
                  onClick={() => apply.mutate({ save_current_as: saveCurrentAs.trim(), exclude: excluded })}
                />
                <Button
                  variant="critical-secondary"
                  size="xs"
                  text="Apply anyway"
                  loading={apply.isPending}
                  onClick={() => apply.mutate({ force: true, exclude: excluded })}
                />
              </Stack>
            </Stack>
          }
        />
      )}

      {result?.applied === true && (
        <Stack gap={8}>
          <InlineNotice type="success" message="Applied to Discord." />
          {result.ignored.length > 0 && (
            <InlineNotice
              type="warning"
              title="Discord ignored some fields"
              message={`Discord didn't apply: ${result.ignored.join(", ")}.`}
            />
          )}
        </Stack>
      )}
    </div>
  );
}
