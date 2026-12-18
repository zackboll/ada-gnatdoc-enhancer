--  SPDX-License-Identifier: Apache-2.0
--  Subprograms that other packages rename. Make and Step are overloaded.
package Renaming_Targets is

   --  A number of items.
   type Count is range 0 .. 1_000;

   --  Read a count from its decimal image.
   --  @param Image Decimal digits.
   --  @return The count.
   function Make (Image : String) return Count;

   --  Convert a natural number.
   --  @param Value At most 1_000.
   --  @return The count.
   function Make (Value : Natural) return Count;

   --  Set a count.
   --  @param Item The count to change.
   --  @param To Its new value.
   procedure Reset (Item : in out Count; To : Count := 0);

   --  Add one.
   --  @param Item The count to change.
   procedure Step (Item : in out Count);

   --  Add one to a copy.
   --  @param Item The count.
   --  @return The next count.
   function Step (Item : Count) return Count;

end Renaming_Targets;
