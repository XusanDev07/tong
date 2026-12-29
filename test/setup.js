import { register } from 'node:module';

const mock = new URL('./sdk-mock.js', import.meta.url).href;
const config = new URL('./config.js', import.meta.url).href;
register(`data:text/javascript,${encodeURIComponent(
  `export const resolve = (name, ctx, next) => /^sdk(\\/|$)/.test(name) ? { url: ${JSON.stringify(mock)}, shortCircuit: true } : /\\/config\\.js$/.test(name) ? { url: ${JSON.stringify(config)}, shortCircuit: true } : next(name, ctx);`,
)}`);
