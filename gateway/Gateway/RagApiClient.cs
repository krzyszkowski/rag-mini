using System.Net.Http.Json;

namespace Gateway;

/// <summary>Typed HttpClient for the Python RAG API.</summary>
public class RagApiClient(HttpClient http)
{
    public async Task<AskResponse> AskAsync(AskRequest request, CancellationToken ct)
    {
        var response = await http.PostAsJsonAsync("/ask", request, ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<AskResponse>(ct);
        return body ?? throw new HttpRequestException("Empty response from the RAG API.");
    }
}
