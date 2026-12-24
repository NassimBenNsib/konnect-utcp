// @utcp/http logs every failed call with console.error(message, error), and the error it passes
// holds the request, including the x-api-key header. Call hideUtcpSecrets([apiKey]) before you
// create the client: console output then shows "[hidden]" wherever a secret would appear.
import { format } from 'node:util';

export function hideUtcpSecrets(secrets) {
  const values = secrets.filter((secret) => typeof secret === 'string' && secret.length >= 4);
  for (const method of ['log', 'info', 'warn', 'error', 'debug']) {
    const original = console[method].bind(console);
    console[method] = (...args) => {
      let text = format(...args);
      for (const secret of values) text = text.split(secret).join('[hidden]');
      original(text);
    };
  }
}
