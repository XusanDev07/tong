import { kv, tasks } from 'sdk';
import { collect } from '../lib/collect.js';
import { sendDigest } from '../lib/send-digest.js';
import { localDate } from '../lib/time.js';

const TRIES = 3;

export default async function (input) {
  const now = Math.floor(Date.now() / 1000);
  const mark = `digest:${localDate(now)}`;
  // Kuniga bitta: jadval ikki marta ishga tushsa ham
  if (!(await kv.add(mark, { at: now }, { ttl: 172800 }))) return;
  const mcp = await collect(now);
  try {
    await sendDigest({ mcp, since: await kv.get('digest:last'), now });
  } catch (error) {
    // Telegram aniq rad etgan bo'lsagina qayta uriniladi. Aloqa uzilsa, ketgan bo'lishi mumkin: takrorlanmaydi
    const attempt = (input?.attempt ?? 1) + 1;
    if (!error.code || attempt > TRIES) throw error;
    await kv.delete(mark);
    await tasks.enqueue('morningDigest', { attempt }, { delay: error.parameters?.retry_after ?? 60 });
    return;
  }
  await kv.set('digest:last', now);
}
