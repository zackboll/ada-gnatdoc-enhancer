--  SPDX-License-Identifier: Apache-2.0
package body Renaming_Targets is

   function Make (Value : Natural) return Count is
   begin
      return Count (Value);
   end Make;

   function Make (Image : String) return Count is
   begin
      return Count'Value (Image);
   end Make;

   procedure Reset (Item : in out Count; To : Count := 0) is
   begin
      Item := To;
   end Reset;

   function Step (Item : Count) return Count is
   begin
      return Item + 1;
   end Step;

   procedure Step (Item : in out Count) is
   begin
      Item := Item + 1;
   end Step;

end Renaming_Targets;
