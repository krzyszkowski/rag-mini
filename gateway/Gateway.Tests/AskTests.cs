using System.Net;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;

namespace Gateway.Tests;

public class AskTests
{
    [Fact]
    public async Task Ask_returns_answer_from_rag_api()
    {
        var ragApi = new FakeRagApi(HttpStatusCode.OK);
        var gateway = CreateGateway(ragApi);

        var response = await gateway.PostAsJsonAsync("/ask", new AskRequest("How do I fix slow KEYS?"));

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var body = await response.Content.ReadFromJsonAsync<AskResponse>();
        Assert.Equal("Use SCAN [1].", body!.Answer);
        Assert.Equal("Fixes", body.Sources[0].Heading);
    }

    [Fact]
    public async Task Ask_retries_when_rag_api_fails_once()
    {
        var ragApi = new FakeRagApi(HttpStatusCode.ServiceUnavailable, HttpStatusCode.OK);
        var gateway = CreateGateway(ragApi);

        var response = await gateway.PostAsJsonAsync("/ask", new AskRequest("question"));

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Equal(2, ragApi.Calls); // first call failed, the retry worked
    }

    [Fact]
    public async Task Ask_returns_502_when_rag_api_stays_down()
    {
        var ragApi = new FakeRagApi(HttpStatusCode.ServiceUnavailable);
        var gateway = CreateGateway(ragApi);

        var response = await gateway.PostAsJsonAsync("/ask", new AskRequest("question"));

        Assert.Equal(HttpStatusCode.BadGateway, response.StatusCode);
        Assert.Equal(6, ragApi.Calls); // 1 try + 5 retries
    }

    [Fact]
    public async Task Ask_retries_when_connecting_hangs()
    {
        // A real handler whose connection never completes, like a pod that was just killed.
        var connects = 0;
        var deadPod = new SocketsHttpHandler
        {
            ConnectTimeout = TimeSpan.FromMilliseconds(50),
            ConnectCallback = async (_, ct) =>
            {
                Interlocked.Increment(ref connects);
                await Task.Delay(Timeout.Infinite, ct);
                return Stream.Null;
            }
        };
        var gateway = CreateGateway(deadPod);

        var response = await gateway.PostAsJsonAsync("/ask", new AskRequest("question"));

        Assert.Equal(HttpStatusCode.BadGateway, response.StatusCode);
        Assert.Equal(6, connects); // 1 try + 5 retries
    }

    /// <summary>Starts the gateway in memory, with the fake instead of the real Python API.</summary>
    private static HttpClient CreateGateway(HttpMessageHandler ragApi)
    {
        var factory = new WebApplicationFactory<Program>().WithWebHostBuilder(builder =>
        {
            builder.UseSetting("RagApi:RetryDelay", "00:00:00.010"); // 10 ms instead of 2 s
            builder.ConfigureTestServices(services =>
                services.AddHttpClient<RagApiClient>().ConfigurePrimaryHttpMessageHandler(() => ragApi));
        });
        return factory.CreateClient();
    }
}

/// <summary>
/// Pretends to be the Python API. Returns the given status codes in order,
/// then keeps repeating the last one.
/// </summary>
public class FakeRagApi(params HttpStatusCode[] statuses) : HttpMessageHandler
{
    public int Calls { get; private set; }

    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
    {
        var status = statuses[Math.Min(Calls, statuses.Length - 1)];
        Calls++;

        var response = new HttpResponseMessage(status);
        if (status == HttpStatusCode.OK)
        {
            response.Content = JsonContent.Create(new AskResponse(
                "Use SCAN [1].",
                [new SourceInfo("redis-timeouts.md", "Fixes", 0.8)]));
        }
        return Task.FromResult(response);
    }
}
