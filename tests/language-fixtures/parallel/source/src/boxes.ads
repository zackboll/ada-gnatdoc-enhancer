--  SPDX-License-Identifier: Apache-2.0
--  A generic formal type named with the word.
generic
   --  Element type.
   type Parallel is private;
package Boxes is

   --  Return the element unchanged.
   --  @param Item An element.
   --  @return The same element.
   function Keep (Item : Parallel) return Parallel;

end Boxes;
