--  SPDX-License-Identifier: Apache-2.0
--  Renamings of subprograms of other packages, of the Ada runtime and of
--  this package. Only the specification of a renaming is rendered.
with Ada.Strings.Unbounded;
with Renaming_Alias;
with Renaming_Targets.Child;
package Renamings is

   --  Owned text.
   subtype Text is Ada.Strings.Unbounded.Unbounded_String;

   --  Copy a string. Of two runtime overloads, the one for strings.
   --  @param Value The characters.
   --  @return Independent text.
   function Own (Value : String) return Text renames Ada.Strings.Unbounded.To_Unbounded_String;

   --  Text of spaces. The other overload of the same runtime function.
   --  @param Length Number of spaces.
   --  @return The text.
   function Blank (Length : Natural) return Text renames Ada.Strings.Unbounded.To_Unbounded_String;

   --  Append a string. A runtime procedure with three overloads.
   --  @param Item The text to change.
   --  @param Tail The characters to append.
   procedure Extend (Item : in out Text; Tail : String) renames Ada.Strings.Unbounded.Append;

   --  Convert a number. The target has an overload for images.
   --  @param Value At most 1_000.
   --  @return The count.
   function From_Number (Value : Natural) return Renaming_Targets.Count renames Renaming_Targets.Make;

   --  Set a count, with other formal names and the same modes.
   --  @param Object The count to change.
   --  @param Value Its new value.
   procedure Clear (Object : in out Renaming_Targets.Count; Value : Renaming_Targets.Count := 0)
     renames Renaming_Targets.Reset;

   --  Read a count, through a library-level package renaming.
   --  @param Image Decimal digits.
   --  @return The count.
   function From_Image (Image : String) return Renaming_Targets.Count renames Renaming_Alias.Make;

   --  Mixed case in the declaration and the renamed name.
   --  @param vALUE The characters.
   --  @return Independent text.
   FUNCTION Mixed_CASE (vALUE : STRING) Return TEXT
     Renames ADA.strings.UNBOUNDED.to_unbounded_STRING;

   --  A renaming of a renaming in a child package.
   --  @param Image Decimal digits.
   --  @return The count.
   function Chained (Image : String) return Renaming_Targets.Count renames Renaming_Targets.Child.Parse;

   --  Add one. An ordinary procedure, with a body.
   --  @param Item The number to change.
   procedure Touch (Item : in out Natural);

   --  Add one. A renaming of Touch, in this package.
   --  @param Item The number to change.
   procedure Poke (Item : in out Natural) renames Touch;

   --  Add one. A renaming of Touch by its expanded name.
   --  @param Item The number to change.
   procedure Prod (Item : in out Natural) renames Renamings.Touch;

   --  Add one. Completed in the body by a renaming-as-body.
   --  @param Item The number to change.
   procedure Bump (Item : in out Natural);

   --  Write a line. Completed in the body by a renaming-as-body of an
   --  overloaded runtime procedure.
   --  @param Item The characters.
   procedure Say (Item : String);

   --  Add one. Completed in the private part by a renaming-as-body.
   --  @param Item The number to change.
   procedure Ping (Item : in out Natural);

private

   procedure Ping (Item : in out Natural) renames Touch;

end Renamings;
