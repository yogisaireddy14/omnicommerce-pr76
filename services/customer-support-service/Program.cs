var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
const string Service = "customer-support-service";
app.MapGet("/health", () => Results.Ok(new { service = Service, status = "UP" }));
app.MapGet("/api/v1/customer-support/{id}", (string id) => Results.Ok(new { service = Service, id, status = "FOUND" }));
app.MapPost("/api/v1/customer-support", (Dictionary<string, object> payload) => Results.Accepted(value: new { service = Service, accepted = true, payload }));
app.Run();
