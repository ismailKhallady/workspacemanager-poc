using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using WorkSpaceManager.BookingService.Data;
using WorkSpaceManager.Shared.DTOs;
using WorkSpaceManager.Shared.Models;
using Xunit;
using Svc = WorkSpaceManager.BookingService.Services.BookingService;

namespace Booking.UnitTests;

/// <summary>
/// Pruebas unitarias de la lógica de reservas. No necesitan red ni SQL Server:
/// se usa el proveedor InMemory de EF Core para aislar la clase BookingService.
/// </summary>
public class BookingServiceTests
{
    private static readonly Guid Tenant = Guid.NewGuid();
    private static readonly Guid User = Guid.NewGuid();

    private static (Svc svc, BookingDbContext db, Desk desk) Crear()
    {
        var options = new DbContextOptionsBuilder<BookingDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString()).Options;
        var db = new BookingDbContext(options);
        var building = new Building { TenantId = Tenant, Name = "Sede" };
        var floor = new Floor { TenantId = Tenant, BuildingId = building.Id, Name = "Planta 1", Building = building };
        var desk = new Desk { TenantId = Tenant, FloorId = floor.Id, DeskNumber = "D-01", IsAvailable = true, Floor = floor };
        db.AddRange(building, floor, desk);
        db.SaveChanges();
        return (new Svc(db, NullLogger<Svc>.Instance), db, desk);
    }

    private static CreateBookingRequest Peticion(Guid? desk, int desde = 9, int hasta = 11) => new()
    {
        DeskId = desk,
        BookingDate = DateTime.UtcNow.Date.AddDays(1),
        StartTime = TimeSpan.FromHours(desde),
        EndTime = TimeSpan.FromHours(hasta),
        Purpose = "Prueba"
    };

    [Fact]
    public async Task Rechaza_reserva_sin_puesto_ni_sala()
    {
        var (svc, _, _) = Crear();
        var r = await svc.CreateBookingAsync(User, Tenant, Peticion(null));
        Assert.False(r.Success);
    }

    [Fact]
    public async Task Rechaza_hora_fin_anterior_a_inicio()
    {
        var (svc, _, desk) = Crear();
        var r = await svc.CreateBookingAsync(User, Tenant, Peticion(desk.Id, 12, 10));
        Assert.False(r.Success);
        Assert.Contains("End time", r.Message);
    }

    [Fact]
    public async Task Crea_reserva_valida()
    {
        var (svc, db, desk) = Crear();
        var r = await svc.CreateBookingAsync(User, Tenant, Peticion(desk.Id));
        Assert.True(r.Success);
        Assert.Equal(1, await db.Bookings.CountAsync());
    }

    [Fact]
    public async Task Detecta_solape_en_el_mismo_puesto()
    {
        var (svc, _, desk) = Crear();
        await svc.CreateBookingAsync(User, Tenant, Peticion(desk.Id, 9, 11));
        var r = await svc.CreateBookingAsync(Guid.NewGuid(), Tenant, Peticion(desk.Id, 10, 12));
        Assert.False(r.Success);
        Assert.Contains("already booked", r.Message);
    }

    [Fact]
    public async Task No_ve_puestos_de_otro_tenant()
    {
        var (svc, _, desk) = Crear();
        var r = await svc.CreateBookingAsync(User, Guid.NewGuid(), Peticion(desk.Id));
        Assert.False(r.Success);
        Assert.Contains("not found", r.Message);
    }
}
