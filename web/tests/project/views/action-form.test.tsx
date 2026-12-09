// @vitest-environment happy-dom
import { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ActionForm } from '@/project/parts';
import { button, cleanup, click, field, mount, type } from './harness';

afterEach(cleanup);

const fields = [
  {
    name: 'id',
    label: 'Identifiant',
    required: true,
    check: (v: string) => (/^[a-z-]+$/.test(v) ? null : 'Des lettres minuscules et des tirets.'),
  },
  { name: 'brief', label: 'Ce que l’équipe doit faire', required: true, multiline: true },
];

describe('ActionForm', () => {
  it('keeps the button off until every required field has a value', async () => {
    const { container } = await mount(<ActionForm fields={fields} submit="Ouvrir" onSubmit={vi.fn()} />);
    expect(button(container, 'Ouvrir').disabled).toBe(true);
    await type(field(container, 'Identifiant'), 'export-csv');
    expect(button(container, 'Ouvrir').disabled).toBe(true);
    await type(field(container, 'Ce que l’équipe doit faire'), '   ');
    expect(button(container, 'Ouvrir').disabled).toBe(true);
    await type(field(container, 'Ce que l’équipe doit faire'), 'Export the requests as CSV.');
    expect(button(container, 'Ouvrir').disabled).toBe(false);
  });

  it('says under a field why its value is refused, and refuses to send it', async () => {
    const onSubmit = vi.fn();
    const { container } = await mount(<ActionForm fields={fields} submit="Ouvrir" onSubmit={onSubmit} />);
    await type(field(container, 'Identifiant'), 'Export CSV');
    await type(field(container, 'Ce que l’équipe doit faire'), 'Export the requests as CSV.');
    expect(container.textContent).toContain('Des lettres minuscules et des tirets.');
    expect(field(container, 'Identifiant').getAttribute('aria-invalid')).toBe('true');
    expect(button(container, 'Ouvrir').disabled).toBe(true);
    container.querySelector('form')!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    expect(onSubmit).not.toHaveBeenCalled();
    await type(field(container, 'Identifiant'), 'export-csv');
    expect(container.textContent).not.toContain('Des lettres minuscules');
  });

  it('sends the values of its fields when the person submits', async () => {
    const onSubmit = vi.fn();
    const { container } = await mount(<ActionForm fields={fields} submit="Ouvrir" onSubmit={onSubmit} initial={{ id: 'export-csv' }} />);
    expect(field(container, 'Identifiant').value).toBe('export-csv');
    await type(field(container, 'Ce que l’équipe doit faire'), 'Export the requests as CSV.');
    await click(button(container, 'Ouvrir'));
    expect(onSubmit).toHaveBeenCalledOnce();
    expect(onSubmit).toHaveBeenCalledWith({ id: 'export-csv', brief: 'Export the requests as CSV.' });
  });

  /** Issue #615: after « Partage enregistré », the warning about a missing recipient showed under the button. */
  it('forgets the last attempt once the submission went through, so a problem it emptied is not shown', async () => {
    function Share() {
      const [recipients, setRecipients] = useState(['client@example.org']);
      return (
        <ActionForm
          fields={[{ name: 'by', label: 'Responsable du partage', required: true }]}
          submit="Enregistrer le partage"
          problem={recipients.length ? null : 'Il manque un destinataire.'}
          onSubmit={async () => setRecipients([])}
        />
      );
    }
    const { container } = await mount(<Share />);
    await type(field(container, 'Responsable du partage'), 'CM');
    await click(button(container, 'Enregistrer le partage'));
    expect(container.textContent).not.toContain('Il manque un destinataire.');
    await click(button(container, 'Enregistrer le partage'));
    expect(container.textContent).toContain('Il manque un destinataire.');
  });

  /** Issue #617: a name typed as --by is committed; the page never said it takes initials. */
  it('says under a --by field that it takes initials, committed to Git', async () => {
    const { container } = await mount(
      <ActionForm fields={[{ name: 'by', label: 'Personne qui décide', required: true }]} submit="Enregistrer" onSubmit={vi.fn()} />,
    );
    expect(container.textContent).toContain('Initiales ou nom d’équipe, pas un nom complet : la CLI les enregistre dans Git.');
  });
});
