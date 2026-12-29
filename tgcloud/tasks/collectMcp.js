import { collect } from '../lib/collect.js';

export default async function () {
  await collect(Math.floor(Date.now() / 1000));
}
