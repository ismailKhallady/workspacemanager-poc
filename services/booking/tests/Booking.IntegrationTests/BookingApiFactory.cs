using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.IdentityModel.Tokens;
using WorkSpaceManager.BookingService.Data;

namespace Booking.IntegrationTests;

/// <summary>
/// Levanta el BookingService completo (HTTP, autenticación, EF Core) contra un SQL Server real.
/// En el pipeline ese SQL Server es un contenedor de servicio efímero, así que cada ejecución
/// parte de una base de datos vacía y no comparte estado con otras ramas.
/// Keycloak se sustituye por una clave de firma local de pruebas.
/// </summary>
public class BookingApiFactory : WebApplicationFactory<Program>
{
    public const string Issuer = "http://keycloak-pruebas/realms/wsm";
    public const string Audience = "workspace-manager-api";
    private static readonly SymmetricSecurityKey Key =
        new(Encoding.UTF8.GetBytes("clave-local-de-pruebas-de-integracion-0123456789abcdef"));

    private readonly string _connection;

    public BookingApiFactory()
    {
        var baseConn = Environment.GetEnvironmentVariable("WSM_SQL_CONNECTION")
            ?? throw new InvalidOperationException(
                "Define WSM_SQL_CONNECTION (en el pipeline la pone el job de integración).");
        // Base de datos propia por ejecución para que las pruebas sean independientes
        _connection = $"{baseConn.TrimEnd(';')};Database=wsm_it_{Guid.NewGuid():N}";
    }

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseEnvironment("Testing");
        builder.ConfigureTestServices(services =>
        {
            services.RemoveAll<DbContextOptions<BookingDbContext>>();
            services.AddDbContext<BookingDbContext>(o => o.UseSqlServer(_connection));
            services.PostConfigure<JwtBearerOptions>(JwtBearerDefaults.AuthenticationScheme, o =>
            {
                o.Authority = null;
                o.MetadataAddress = string.Empty;
                o.Configuration = null;
                o.ConfigurationManager = null;
                o.TokenValidationParameters = new TokenValidationParameters
                {
                    ValidIssuer = Issuer,
                    ValidAudience = Audience,
                    IssuerSigningKey = Key,
                    ValidateIssuer = true,
                    ValidateAudience = true,
                    ValidateLifetime = true,
                    ValidateIssuerSigningKey = true,
                };
            });
        });
    }

    /// <summary>Crea el esquema desde el modelo de EF y ejecuta la siembra que reciba.</summary>
    public void PrepararBaseDeDatos(Action<BookingDbContext> sembrar)
    {
        using var scope = Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<BookingDbContext>();
        db.Database.EnsureDeleted();
        db.Database.EnsureCreated();
        sembrar(db);
        db.SaveChanges();
    }

    public void BorrarBaseDeDatos()
    {
        using var scope = Services.CreateScope();
        scope.ServiceProvider.GetRequiredService<BookingDbContext>().Database.EnsureDeleted();
    }

    public static string Token(Guid userId, Guid tenantId)
    {
        var claims = new[]
        {
            new Claim(JwtRegisteredClaimNames.Sub, userId.ToString()),
            new Claim("tenant_id", tenantId.ToString()),
        };
        var jwt = new JwtSecurityToken(Issuer, Audience, claims, expires: DateTime.UtcNow.AddMinutes(10),
            signingCredentials: new SigningCredentials(Key, SecurityAlgorithms.HmacSha256));
        return new JwtSecurityTokenHandler().WriteToken(jwt);
    }
}
