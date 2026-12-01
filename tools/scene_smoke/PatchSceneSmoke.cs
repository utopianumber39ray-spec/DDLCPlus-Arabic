using System;
using System.IO;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

internal static class PatchSceneSmoke
{
    private static int Main(string[] args)
    {
        if (args.Length != 2)
        {
            Console.Error.WriteLine("Usage: PatchSceneSmoke <input-DDLC.dll> <output-DDLC.dll>");
            return 2;
        }
        try
        {
            var resolver = new DefaultAssemblyResolver();
            resolver.AddSearchDirectory(Path.GetDirectoryName(Path.GetFullPath(args[0])));
            var parameters = new ReaderParameters { AssemblyResolver = resolver };
            using (var module = ModuleDefinition.ReadModule(args[0], parameters))
            {
                if (module.AssemblyReferences.Any(reference => reference.Name == "ArabicSceneSmoke"))
                {
                    throw new InvalidDataException("Input already contains the scene-smoke hook");
                }
                var helperAssembly = new AssemblyNameReference("ArabicSceneSmoke", new Version(1, 0, 0, 0));
                module.AssemblyReferences.Add(helperAssembly);
                var helperType = new TypeReference("", "ArabicSceneSmoke", module, helperAssembly);
                var mainType = module.Types.Single(type => type.FullName == "RenpyMainBase");
                var tick = new MethodReference("Tick", module.TypeSystem.Void, helperType);
                tick.Parameters.Add(new ParameterDefinition(mainType));
                var update = mainType.Methods.Single(method => method.Name == "Update" && method.Parameters.Count == 0);
                var processor = update.Body.GetILProcessor();
                var first = update.Body.Instructions[0];
                processor.InsertBefore(first, processor.Create(OpCodes.Ldarg_0));
                processor.InsertBefore(first, processor.Create(OpCodes.Call, tick));
                module.Write(args[1]);
            }
            Console.WriteLine("SCENE_SMOKE_HOOK_INSTALLED");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
    }
}
