import { cleanup } from '../lib/store.js';

export default () => cleanup(Math.floor(Date.now() / 1000));
