var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
const string Service = "loyalty-service";
app.MapGet("/health", () => Results.Ok(new { service = Service, status = "UP" }));
app.MapGet("/api/v1/loyalty/{id}", (string id) => Results.Ok(new { service = Service, id, status = "FOUND", version = "v2" }));
app.MapPost("/api/v1/loyalty", (Dictionary<string, object> payload) => Results.Accepted(value: new { service = Service, accepted = true, payload }));
app.Run();
