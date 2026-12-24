/** An error whose message is meant for the player. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly gone = false,
  ) {
    super(message);
  }
}
