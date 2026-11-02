export class ApiError extends Error {
  constructor(status, response) {
    super(response.error || 'Local service unavailable');
    this.status = status;
    this.admission = response.admission;
    this.commandId = response.command_id;
  }
}

export function pendingAfterError(identifier, error) {
  // A lost response, generic 500, or missing GET is never evidence of rejection.
  return error instanceof ApiError && [400, 409, 413, 503].includes(error.status)
    && error.admission === 'not_admitted' && error.commandId === identifier ? null : identifier;
}
