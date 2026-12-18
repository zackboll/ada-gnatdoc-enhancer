--  SPDX-License-Identifier: Apache-2.0
--  A child package that renames its parent's overloaded subprograms.
package Renaming_Targets.Child is

   --  Read a count, by the parent's Make for images.
   --  @param Text Decimal digits.
   --  @return The count.
   function Parse (Text : String) return Count renames Renaming_Targets.Make;

   --  Add one, by the parent's procedure Step.
   --  @param Object The count to change.
   procedure Advance (Object : in out Count) renames Renaming_Targets.Step;

end Renaming_Targets.Child;
