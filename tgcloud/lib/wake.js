import { api } from 'sdk';
import { OWNER_ID } from './config.js';

/** Kompyuterdagi agentni darhol uyg'otadi: u botning "yozyapti" belgisini ko'radi. Bo'lmasa bir daqiqada o'zi so'raydi. */
export const wake = () => api.sendChatAction({ chat_id: OWNER_ID, action: 'typing' }).catch(() => {});
