/** Saving the profile from the page: who decides and why, then the same server path as the `profile` commands. Shared by
 * the Blueprint editors and the settings list (#614, #665). */
import { useState } from 'react';
import { TextField } from '@/shared/ui/core';
import { toast } from '@/shared/ui/toast';
import { ApiError, cliMessage, saveProfile } from '../api';
import { invalidate, reportTouched, showTerminal } from '../query';
import { BY_HINT, useRemembered } from '../parts';
import { errorText } from '../refusals';
import type { Profile } from '../types';

/** Who saves the profile and why: the server writes them in its history of changes, like every `profile` command (#614). */
export function useSaver() {
  const [by, setBy] = useRemembered('decider');
  const [reason, setReason] = useState('');
  return {
    by: by.trim(),
    reason: reason.trim(),
    ready: !!by.trim() && !!reason.trim(),
    clear: () => setReason(''),
    fields: (
      <div className="row wrap">
        <TextField label="Tes initiales" hint={BY_HINT} value={by} onChange={(e) => setBy(e.target.value)} required />
        <TextField
          label="Raison du changement"
          hint="Gardée dans l’historique du profil."
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          required
        />
      </div>
    ),
  };
}

export async function save(next: Profile | string, by: string, reason: string) {
  const text = typeof next === 'string' ? next : `${JSON.stringify(next, null, 2)}\n`;
  try {
    const result = await saveProfile(text, by, reason);
    if (result.code !== 0) {
      toast({ tone: 'danger', title: 'Profil refusé, version précédente remise', text: cliMessage(result).slice(0, 240), lang: 'en' });
      return false;
    }
    const named = reportTouched(['sync'], result.stdout);
    toast({
      tone: 'success',
      title: 'Profil enregistré et instructions synchronisées',
      text: named.length
        ? `${named.length} tâche(s) consultée(s) sous les règles précédentes : la liste est affichée sur la page.`
        : undefined,
    });
    invalidate();
    return result;
  } catch (e) {
    if (e instanceof ApiError && e.status === 409 && e.reason === 'not-initialized') invalidate('project');
    // A lower guard, public research or a regulation dropped is the person's decision at a terminal.
    const shown = errorText(e as Error);
    if (e instanceof ApiError && e.command)
      showTerminal({
        title: 'Changement du profil : à faire dans ton terminal',
        why: shown.text,
        lang: shown.lang,
        detail: shown.detail,
        command: e.command,
        after:
          'Remplace NAME par tes initiales ou l’identifiant de ton équipe, et WHY par la raison. La commande demande de confirmer ; reviens ici et actualise.',
      });
    else toast({ tone: 'danger', title: 'Enregistrement impossible', text: shown.text, lang: shown.lang });
    return false;
  }
}
