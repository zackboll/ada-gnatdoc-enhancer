--  SPDX-License-Identifier: Apache-2.0
with Boxes;
with Crates;

--  An instance named with the word.
package Instances is

   --  Instance for integers.
   package Parallel is new Boxes (Integer);

   --  Use the instance.
   --  @param Value A value.
   --  @return The same value.
   function Keep (Value : Integer) return Integer;

   --  Instance with a type named with the word.
   package Kept is new Crates (Integer);

   --  Read a record of that type.
   --  @param Item The record.
   --  @return Its element.
   function Open (Item : Kept.Parallel) return Integer;

end Instances;
