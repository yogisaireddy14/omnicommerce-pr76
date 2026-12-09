var builder = WebApplication.CreateBuilder(args);
builder.Services.AddHttpClient();
var app = builder.Build();
const string Service = "customer-support-service";
app.MapGet("/health", () => Results.Ok(new { service = Service, status = "UP" }));
app.MapGet("/api/v1/customer-support/{id}", (string id) => Results.Ok(new { service = Service, id, status = "FOUND" }));
app.MapPost("/api/v1/customer-support", (Dictionary<string, object> payload) => Results.Accepted(value: new { service = Service, accepted = true, payload }));
// Support agents can correct a customer's display name; names are kept to 80 characters.
app.MapPut("/api/v1/customer-support/{id}/customer-name", async (string id, Dictionary<string, string> body, IHttpClientFactory http) => {
    var name = body["name"].Length > 80 ? body["name"].Substring(0, 80) : body["name"];
    await http.CreateClient().PutAsJsonAsync($"{Environment.GetEnvironmentVariable("USER_SERVICE_URL")}/api/v1/user/{id}/name", new { name });
    return Results.Ok(new { id, name });
});
app.Run();
