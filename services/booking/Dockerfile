# Imagen del servicio booking. Contexto de construcción: raíz del repositorio.
FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /repo
COPY global.json ./
COPY shared/ shared/
COPY services/booking/src/ services/booking/src/
RUN dotnet publish services/booking/src/BookingService.csproj -c Release -o /app

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /app .
ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
ENTRYPOINT ["dotnet", "WorkSpaceManager.BookingService.dll"]
