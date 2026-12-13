namespace Gateway;

// Same JSON shape as the Python API (api.py).
public record AskRequest(string Question);

public record SourceInfo(string Source, string Heading, double Score);

public record AskResponse(string Answer, List<SourceInfo> Sources);
