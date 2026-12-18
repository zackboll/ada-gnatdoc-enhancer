--  SPDX-License-Identifier: Apache-2.0
--  Renamings in a package that also declares an instance and a package
--  renaming, like Market.Validation.Statistics.Trials.
with Ada.Containers.Indefinite_Holders;
with Ada.Strings.Unbounded;
with Renaming_Targets;
package Renaming_Holders is

   --  Holders of strings.
   package Names is new Ada.Containers.Indefinite_Holders (String);

   --  A shorter name for the targets.
   package Targets renames Renaming_Targets;

   --  Hold a string. A subprogram of the instance.
   --  @param Item The characters.
   --  @return The holder.
   function Hold (Item : String) return Names.Holder renames Names.To_Holder;

   --  Convert a number, through the package renaming above.
   --  @param Value At most 1_000.
   --  @return The count.
   function Via_Targets (Value : Natural) return Targets.Count renames Targets.Make;

   --  Copy a string, as in the framework.
   --  @param Value The characters.
   --  @return Independent text.
   function Own (Value : String) return Ada.Strings.Unbounded.Unbounded_String
     renames Ada.Strings.Unbounded.To_Unbounded_String;

end Renaming_Holders;
