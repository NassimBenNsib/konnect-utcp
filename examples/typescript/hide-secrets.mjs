// @utcp/http logs every failed call with console.error(message, error), and the error it passes
// holds the request, including the x-api-key header. Call hideUtcpSecrets([apiKey]) before you
// create the client: console output then shows "[hidden]" wherever a secret would appear.
// Pass the exact value the client sends: read it from the same place the client does.
import { format } from 'node:util';

export function hideUtcpSecrets(secrets) {
  const values = secrets.filter((secret) => typeof secret === 'string' && secret.length >= 4);
  if (values.length === 0) {
    // Fail closed: without the real value there is nothing to hide, and the key would print.
    throw new Error('hideUtcpSecrets needs the secret to hide, such as your Konnect API key.');
  }
  for (const method of ['log', 'info', 'warn', 'error', 'debug']) {
    const original = console[method].bind(console);
    console[method] = (...args) => {
      let text = format(...args);
      for (const secret of values) text = text.split(secret).join('[hidden]');
      original(text);
    };
  }
}
