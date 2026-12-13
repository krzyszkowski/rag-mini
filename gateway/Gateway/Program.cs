using Gateway;
using OpenTelemetry.Trace;
using Polly;

var builder = WebApplication.CreateBuilder(args);

builder.Services
    .AddHttpClient<RagApiClient>(client =>
        client.BaseAddress = new Uri(builder.Configuration["RagApi:BaseUrl"] ?? "http://localhost:8000"))
    // Connecting inside the cluster takes milliseconds. Without this limit, connecting to
    // a pod that was just killed can hang for the whole attempt timeout (60 s).
    .UseSocketsHttpHandler((handler, _) => handler.ConnectTimeout = TimeSpan.FromSeconds(2))
    .AddStandardResilienceHandler(options =>
    {
        // Retry, circuit breaker and timeouts in one. Retries also apply to POST:
        // fine here because /ask only reads, so asking twice does no harm.

        // LLM answers take 10-20 s. The defaults (10 s per attempt, 30 s in total) are too short.
        options.AttemptTimeout.Timeout = TimeSpan.FromSeconds(60);
        options.TotalRequestTimeout.Timeout = TimeSpan.FromMinutes(3);

        // Must be at least twice the attempt timeout, or startup validation fails.
        options.CircuitBreaker.SamplingDuration = TimeSpan.FromMinutes(2);

        // New pods need about 10 s to start, so keep trying for longer than that:
        // 5 retries, waiting roughly 2, 4, 5, 5, 5 s (random jitter makes it vary).
        options.Retry.MaxRetryAttempts = 5;
        options.Retry.MaxDelay = TimeSpan.FromSeconds(5);

        // Configurable so tests don't wait for real back-off delays.
        options.Retry.Delay = builder.Configuration.GetValue("RagApi:RetryDelay", TimeSpan.FromSeconds(2));
    });

// Traces go to Jaeger only when the endpoint is set (k8s/config.yaml), so tests and local runs skip it.
// Service name and pod name come from the standard OTEL_* environment variables.
if (builder.Configuration["OTEL_EXPORTER_OTLP_ENDPOINT"] is not null)
{
    builder.Services.AddOpenTelemetry().WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation(options =>
            options.Filter = context => context.Request.Path != "/health") // probes are only noise
        .AddHttpClientInstrumentation() // one span per attempt, so retries are visible
        .AddOtlpExporter());
}

var app = builder.Build();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

app.MapPost("/ask", async (AskRequest request, RagApiClient rag, CancellationToken ct) =>
{
    try
    {
        return Results.Ok(await rag.AskAsync(request, ct));
    }
    catch (Exception ex) when (ex is HttpRequestException or ExecutionRejectedException
        || (ex is OperationCanceledException && !ct.IsCancellationRequested))
    {
        // HttpRequestException: still failing after all retries.
        // ExecutionRejectedException: circuit breaker open, or timed out (Polly).
        // OperationCanceledException: could not connect in time (and the user didn't cancel).
        return Results.Problem("The RAG service is not available.", statusCode: StatusCodes.Status502BadGateway);
    }
});

app.Run();

// Lets the tests start the app with WebApplicationFactory<Program>.
public partial class Program;
