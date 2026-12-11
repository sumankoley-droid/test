export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;

  constructor(status: number, message: string, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

type ValidationIssue = { loc?: unknown[]; msg?: string };
type ErrorBody = { error?: { code?: string; message?: string }; detail?: unknown };

function describeIssue(issue: ValidationIssue): string {
  const field = Array.isArray(issue.loc) ? String(issue.loc[issue.loc.length - 1] ?? "") : "";
  const message = issue.msg ?? "Invalid value";
  return field && field !== "body" ? `${field.replace(/_/g, " ")}: ${message}` : message;
}

/** Turn any FastAPI error response into an ApiError with a readable message. */
export async function toApiError(response: Response): Promise<ApiError> {
  let message = `Request failed (${response.status})`;
  let code: string | undefined;
  try {
    const body = (await response.json()) as ErrorBody;
    if (body.error?.message) {
      message = body.error.message;
      code = body.error.code;
    } else if (typeof body.detail === "string") {
      message = body.detail;
    } else if (Array.isArray(body.detail)) {
      message = (body.detail as ValidationIssue[]).map(describeIssue).join(". ");
      code = "validation_error";
    }
  } catch {
    // Not JSON: keep the generic message.
  }
  return new ApiError(response.status, message, code);
}
