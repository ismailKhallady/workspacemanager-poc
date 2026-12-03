# Imagen del servicio spaces. Contexto de construcción: raíz del repositorio.
FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /repo
COPY global.json ./
COPY shared/ shared/
COPY services/spaces/src/ services/spaces/src/
RUN dotnet publish services/spaces/src/SpaceManagementService.csproj -c Release -o /app

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /app .
ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
ENTRYPOINT ["dotnet", "WorkSpaceManager.SpaceManagementService.dll"]
