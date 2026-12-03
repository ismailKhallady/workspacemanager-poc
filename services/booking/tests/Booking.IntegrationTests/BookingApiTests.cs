using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using WorkSpaceManager.Shared.Models;
using Xunit;

namespace Booking.IntegrationTests;

/// <summary>
/// Pruebas de integración: recorren la API HTTP del BookingService, la autenticación JWT
/// y las consultas reales de EF Core traducidas a SQL Server.
/// </summary>
public class BookingApiTests : IClassFixture<BookingApiFactory>, IDisposable
{
    private readonly BookingApiFactory _factory;
    private readonly Guid _tenant = Guid.NewGuid();
    private readonly Guid _user = Guid.NewGuid();
    private readonly Guid _otroUser = Guid.NewGuid();
    private readonly Guid _deskId;

    public BookingApiTests(BookingApiFactory factory)
    {
        _factory = factory;
        var building = new Building { TenantId = _tenant, Name = "Sede central" };
        var floor = new Floor { TenantId = _tenant, BuildingId = building.Id, Name = "Planta 2" };
        var desk = new Desk { TenantId = _tenant, FloorId = floor.Id, DeskNumber = "P2-14", IsAvailable = true };
        _deskId = desk.Id;
        // Las reservas tienen clave ajena a Users: en SQL Server real hay que dar de alta a los usuarios
        // (con la base InMemory de las pruebas unitarias esto no se detecta).
        var usuarios = new[] { _user, _otroUser }.Select((id, i) => new User
        {
            Id = id, TenantId = _tenant, EmployeeId = $"E{i}", FirstName = "Prueba", LastName = $"{i}",
            Email = $"prueba{i}@wsm.local"
        });
        _factory.PrepararBaseDeDatos(db => { db.AddRange(building, floor, desk); db.AddRange(usuarios); });
    }

    private HttpClient Cliente(Guid user)
    {
        var c = _factory.CreateClient();
        c.DefaultRequestHeaders.Authorization =
            new AuthenticationHeaderValue("Bearer", BookingApiFactory.Token(user, _tenant));
        return c;
    }

    private object Reserva(int desde, int hasta) => new
    {
        deskId = _deskId,
        bookingDate = DateTime.UtcNow.Date.AddDays(2),
        startTime = $"{desde:00}:00:00",
        endTime = $"{hasta:00}:00:00",
        purpose = "Prueba de integración"
    };

    [Fact]
    public async Task Sin_token_devuelve_401()
    {
        var resp = await _factory.CreateClient().PostAsJsonAsync("/api/bookings", Reserva(9, 10));
        Assert.Equal(HttpStatusCode.Unauthorized, resp.StatusCode);
    }

    [Fact]
    public async Task Crea_y_recupera_una_reserva_en_SQL_Server()
    {
        var c = Cliente(_user);
        var alta = await c.PostAsJsonAsync("/api/bookings", Reserva(9, 11));
        Assert.Equal(HttpStatusCode.OK, alta.StatusCode);

        var mias = await c.GetAsync("/api/bookings/my-bookings");
        Assert.Equal(HttpStatusCode.OK, mias.StatusCode);
        Assert.Contains("P2-14", await mias.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task Solape_en_el_mismo_puesto_devuelve_400()
    {
        Assert.Equal(HttpStatusCode.OK, (await Cliente(_user).PostAsJsonAsync("/api/bookings", Reserva(9, 11))).StatusCode);
        var otra = await Cliente(_otroUser).PostAsJsonAsync("/api/bookings", Reserva(10, 12));
        Assert.Equal(HttpStatusCode.BadRequest, otra.StatusCode);
    }

    public void Dispose() => _factory.BorrarBaseDeDatos();
}
