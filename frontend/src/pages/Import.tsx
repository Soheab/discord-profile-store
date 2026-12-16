import { UploadIcon } from "@discord-mana/icons";
import { Button, InlineNotice, Stack, Text, TextArea, TextInput } from "@discord-mana/components";
import { useMutation } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useNavigate } from "react-router";

import { api, errorMessage } from "../api/client.ts";
import { useInvalidateProfiles } from "../api/hooks.ts";
import { LinkButton, Page, Section } from "../components/ui.tsx";

export function ImportPage() {
  const fileId = useId();
  const navigate = useNavigate();
  const invalidate = useInvalidateProfiles();
  const [bundle, setBundle] = useState("");
  const [name, setName] = useState("");
  const [fileError, setFileError] = useState<string | null>(null);

  const importMutation = useMutation({
    mutationFn: () =>
      api.importBundle(name.trim() === "" ? { bundle } : { bundle, name: name.trim() }),
    onSuccess: async (created) => {
      await invalidate();
      await navigate(`/profiles/${created.id}`);
    },
  });

  return (
    <Page title="Import profile" actions={<LinkButton to="/profiles" text="Saved profiles" />}>
      <Section
        title="Import a share file"
        description="Upload a .profilestore.json file or paste its JSON contents below to save it as a new snapshot."
      >
        <Stack gap={16}>
          <div className="image-input">
            <label htmlFor={fileId}>
              <Text variant="body-sm/medium">Share file (.json)</Text>
            </label>
            <input
              id={fileId}
              type="file"
              accept=".json,application/json"
              onChange={async (event) => {
                const file = event.target.files?.[0];
                if (file === undefined) {
                  return;
                }
                setFileError(null);
                try {
                  setBundle(await file.text());
                } catch {
                  setFileError("Couldn't read that file.");
                }
              }}
            />
          </div>

          <TextInput
            label="Snapshot name (optional)"
            placeholder="Imported profile"
            maxLength={100}
            value={name}
            onChange={setName}
          />

          <TextArea
            label="Bundle JSON"
            placeholder='{"version": ...}'
            value={bundle}
            onChange={setBundle}
          />

          {fileError !== null && <InlineNotice type="critical" message={fileError} />}
          {importMutation.isError && <InlineNotice type="critical" message={errorMessage(importMutation.error)} />}

          <div>
            <Button
              icon={UploadIcon} text="Import snapshot"
              disabled={bundle.trim() === ""}
              loading={importMutation.isPending}
              onClick={() => importMutation.mutate()}
            />
          </div>
        </Stack>
      </Section>
    </Page>
  );
}
