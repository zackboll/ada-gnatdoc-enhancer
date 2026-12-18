--  SPDX-License-Identifier: Apache-2.0
--  A generic formal type named with the word.
generic
   --  Element type.
   type Some is private;
package Boxes is

   --  Return the element unchanged.
   --  @param Item An element.
   --  @return The same element.
   function Keep (Item : Some) return Some;

end Boxes;
